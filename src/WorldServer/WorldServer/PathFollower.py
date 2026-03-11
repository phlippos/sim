import rclpy
from rclpy.node import Node
import math
from statistics import median
from geometry_msgs.msg import TwistStamped
from builtin_interfaces.msg import Time as TimeMsg

def _float_to_time_msg(t: float) -> TimeMsg:
    sec = int(math.floor(t))
    nanosec = int((t - sec) * 1e9)
    # güvenlik
    nanosec = max(0, min(nanosec, 999_999_999))
    msg = TimeMsg()
    msg.sec = sec
    msg.nanosec = nanosec
    return msg

def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def _stamp_to_sec(stamp) -> float:
    if stamp is None:
        return None
    sec = getattr(stamp, "sec", None)
    nsec = getattr(stamp, "nanosec", None)
    if sec is None or nsec is None:
        return None
    return float(sec) + float(nsec) * 1e-9

def _infer_dt_plan_from_pose_stamps(poses, fallback: float) -> float:
    if not poses or len(poses) < 2:
        return fallback
    ts = []
    for ps in poses:
        t = _stamp_to_sec(getattr(getattr(ps, "header", None), "stamp", None))
        if t is not None:
            ts.append(t)
    if len(ts) < 2:
        return fallback
    dts = [(ts[i + 1] - ts[i]) for i in range(len(ts) - 1)]
    dts = [dt for dt in dts if dt > 0.0]
    return median(dts) if dts else fallback


class PathFollower(Node):
    def __init__(self):
        super().__init__("PathFollowerHelperNode")

        self._plan_buffer: dict = {}  # agent_id -> plan dict

        # defaults
        self._dt_plan_default: float = 0.2
        self._eps: float = 1e-9

        # gains
        self._k_p: float = 0.6          # [1/s] position -> speed feedback
        self._k_theta: float = 2.0      # [1/s] heading P
        self._k_turn: float = 1.0       # [1/rad] corner slowdown gain
        self._v_blend_ratio: float = 0.5  # v_blend = ratio * v_nom (yaw blending)

        # time sync
        self._time_slack_sec: float = 0.3
        self._index_monotonic: bool = True

        # lookahead
        self._lookahead_min_steps: int = 2
        self._lookahead_nom_steps: int = 7
        self._lookahead_max_steps: int = 12
        self._lookahead_v_nom: float = 1.0
        self._lookahead_speed_gain: float = (
            (self._lookahead_nom_steps - self._lookahead_min_steps) / self._lookahead_v_nom
        )

        # stop shaping
        self._stop_window_dist_default: float = 0.6

        # sim dt (istersen Config'den çek)
        self._dt_sim_default: float = 0.1

        self._orca_pub_by_agent: dict[str, any] = {}
        self._orca_topic_prefix = "/orca"     # istersen parametre yaparsın
        self._frame_id = "map"

    
    # ----------------- small math helpers -----------------
    def _wrap_pi(self, a: float) -> float:
        while a > math.pi:
            a -= 2.0 * math.pi
        while a < -math.pi:
            a += 2.0 * math.pi
        return a

    def _angle_lerp(self, a: float, b: float, t: float) -> float:
        d = self._wrap_pi(b - a)
        return self._wrap_pi(a + t * d)

    def _accel_limit(self, v_prev: float, v_des: float, a_max: float, dt_sim: float) -> float:
        dv = v_des - v_prev
        dv_lim = _clamp(dv, -a_max * dt_sim, a_max * dt_sim)
        return v_prev + dv_lim

    def _ang_accel_limit(self, w_prev: float, w_des: float, alpha_max: float, dt_sim: float) -> float:
        dw = w_des - w_prev
        dw_lim = _clamp(dw, -alpha_max * dt_sim, alpha_max * dt_sim)
        return w_prev + dw_lim
    # ----------------- publisher ------------------
    def _get_orca_pub(self, agent_id: str):
        pub = self._orca_pub_by_agent.get(agent_id)
        if pub is None:
            topic = f"{self._orca_topic_prefix}/agent{agent_id}/preferred_velocity"
            pub = self.create_publisher(TwistStamped, topic, 10)
            self._orca_pub_by_agent[agent_id] = pub
        return pub

    def publish_for_orca(self, agent, current_t: float, dt_sim: float):
        agent_id = agent.getAgentId()
        vx, vy, w = self.compute_ref_control(agent, current_t, dt_sim)
        TwistType = type(agent.getControl())
        agent.setControl(TwistType(vx,vy,w), now=current_t)
        msg = TwistStamped()
        msg.header.stamp = _float_to_time_msg(current_t)   # sim-time float → builtin Time
        msg.header.frame_id = self._frame_id               # "map"
        msg.twist.linear.x = float(vx)
        msg.twist.linear.y = float(vy)
        msg.twist.linear.z = 0.0
        msg.twist.angular.x = 0.0
        msg.twist.angular.y = 0.0
        msg.twist.angular.z = float(w)

        pub = self._get_orca_pub(agent_id)
        pub.publish(msg)

    def publish_all_for_orca(self, world_model, current_t: float, dt_sim: float):
        # önce planları güncelle
        self.load_plan(world_model)

        def _pub(agent):
            # sadece aktif planı olanlara publish
            if agent.getAgentId() in self._plan_buffer:
                self.publish_for_orca(agent, current_t, dt_sim)

        world_model.forEachAgent(_pub)  # agentları deterministik sırayla geziyor :contentReference[oaicite:7]{index=7}


    # ----------------- plan buffer access -----------------
    def get_dt_plan(self, agent_id) -> float:
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return self._dt_plan_default
        dt_plan = plan.get("dt_plan", None)
        if dt_plan is None or dt_plan <= 0.0:
            return self._dt_plan_default
        return float(dt_plan)

    def get_time_slack_steps(self, agent_id) -> int:
        dt_plan = self.get_dt_plan(agent_id)
        return max(1, int(round(self._time_slack_sec / dt_plan)))

    def get_last_i(self, agent_id) -> int:
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return 0
        return int(plan.get("last_i", 0))

    def set_last_i(self, agent_id, i: int) -> None:
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return
        N = int(plan.get("N", 0))
        if N > 0:
            i = max(0, min(i, N - 1))
        plan["last_i"] = int(i)

    def get_pose_by_idx(self, agent_id, idx: int):
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return None
        poses = plan["poses"]
        N = plan["N"]
        if N <= 0:
            return None

        # python indexing support: -1 -> last
        if idx < 0:
            idx = N + idx
        idx = max(0, min(idx, N - 1))
        return poses[idx].pose  # geometry_msgs/Pose

    # ----------------- tracking helpers -----------------
    def get_min_spatial_error_idx(self, path_poses, window, pose_now) -> int:
        min_i = -1
        min_e = float("inf")
        for p_i in window:
            pos = path_poses[p_i].pose.position
            dx = pos.x - pose_now.x
            dy = pos.y - pose_now.y
            e = math.hypot(dx, dy)
            if e < min_e:
                min_e = e
                min_i = p_i
        return min_i

    def compute_index_with_slack(self, agent_id, pose_now, current_t: float) -> int:
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return 0

        poses = plan["poses"]
        N = plan["N"]
        if N <= 0:
            return 0

        t0 = plan["t0"]
        dt_plan = plan["dt_plan"]
        slack = self.get_time_slack_steps(agent_id)

        i_nom = int(round((current_t - t0) / dt_plan))
        i_nom = max(0, min(i_nom, N - 1))

        start = max(0, i_nom - slack)
        end = min(N - 1, i_nom + slack)
        window = range(start, end + 1)

        i_min = self.get_min_spatial_error_idx(poses, window, pose_now)
        if i_min < 0:
            i_min = i_nom

        last_i = self.get_last_i(agent_id)
        i_best = max(i_min, last_i) if self._index_monotonic else i_min

        self.set_last_i(agent_id, i_best)
        return i_best

    def select_lookahead_index(self, agent_id, i_best: int, v_hint: float) -> int:
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            return i_best
        N = plan["N"]
        if N <= 0:
            return i_best

        lookahead_candidate = self._lookahead_min_steps + self._lookahead_speed_gain * abs(v_hint)
        L = int(round(_clamp(lookahead_candidate, self._lookahead_min_steps, self._lookahead_max_steps)))
        return min(i_best + L, N - 1)

    def segment_heading(self, agent_id, i: int) -> float:
        plan = self._plan_buffer.get(agent_id)
        if not plan or plan["N"] < 2:
            return 0.0
        poses = plan["poses"]
        N = plan["N"]
        i0 = max(0, min(i, N - 2))
        p0 = poses[i0].pose.position
        p1 = poses[i0 + 1].pose.position
        return math.atan2(p1.y - p0.y, p1.x - p0.x)

    def turn_slowdown_factor(self, agent_id, i: int, k_turn: float | None = None) -> float:
        plan = self._plan_buffer.get(agent_id)
        if not plan or plan["N"] < 3:
            return 1.0
        poses = plan["poses"]
        N = plan["N"]
        if i >= N - 2:
            return 1.0

        k = self._k_turn if k_turn is None else k_turn

        p0 = poses[i].pose.position
        p1 = poses[i + 1].pose.position
        p2 = poses[i + 2].pose.position

        h1 = math.atan2(p1.y - p0.y, p1.x - p0.x)
        h2 = math.atan2(p2.y - p1.y, p2.x - p1.x)
        dphi = abs(self._wrap_pi(h2 - h1))

        return 1.0 / (1.0 + k * dphi)

    def goal_speed_limit(self, d_goal: float, d_stop: float, a_max: float, v_current: float) -> float:
        if d_goal <= 0.0:
            return 0.0

        # stop window scaling
        s_stop = 1.0
        if d_goal < d_stop:
            s_stop = _clamp(d_goal / max(d_stop, self._eps), 0.0, 1.0)
        v1 = v_current * s_stop

        # braking limit
        v_brake = math.sqrt(max(0.0, 2.0 * a_max * d_goal))
        return min(v1, v_brake)

    # ----------------- MAIN: reference control (v_x, v_y, omega) -----------------
    def compute_ref_control(self, agent, current_t: float, dt_sim: float | None = None):
        agent_id = agent.getAgentId()
        plan = self._plan_buffer.get(agent_id)
        if not plan:
            # plan yoksa dur
            TwistType = type(agent.getControl())
            u0 = TwistType(0.0, 0.0, 0.0)
            return u0

        dt_sim = self._dt_sim_default if dt_sim is None else float(dt_sim)

        pose_now = agent.getPose()          # Pose(x,y,theta)
        ctrl_prev = agent.getControl()      # Twist(wx,wy,omega) (last desired)
        v_prev = math.hypot(ctrl_prev.wx, ctrl_prev.wy)

        # limits
        v_max = agent.getLimSpeed()         # max linear speed :contentReference[oaicite:2]{index=2}
        a_max = agent.getLimAccel()         # max linear accel :contentReference[oaicite:3]{index=3}
        w_max = agent.getLimTurn()          # max omega :contentReference[oaicite:4]{index=4}
        alpha_max = agent.getAlphaMax()     # max angular accel :contentReference[oaicite:5]{index=5}

        # plan timing
        t0 = plan["t0"]
        if current_t < t0:
            # plan başlamadan bekle
            TwistType = type(ctrl_prev)
            return TwistType(0.0, 0.0, 0.0)

        poses = plan["poses"]
        N = plan["N"]
        if N <= 0:
            TwistType = type(ctrl_prev)
            return TwistType(0.0, 0.0, 0.0)

        # v_hint for lookahead
        v_hint = v_prev

        i_best = self.compute_index_with_slack(agent_id, pose_now, current_t)
        i_la = self.select_lookahead_index(agent_id, i_best, v_hint)

        # if at end -> stop
        if i_best >= N - 1:
            TwistType = type(ctrl_prev)
            return TwistType(0.0, 0.0, 0.0)

        # lookahead vector
        p_la = poses[i_la].pose.position
        rx = p_la.x - pose_now.x
        ry = p_la.y - pose_now.y
        d_la = math.hypot(rx, ry)
        print(f"x : {p_la.x} y : {p_la.y} , current pos : {pose_now.x} , {pose_now.y}")
        if d_la < self._eps:
            ex, ey = 0.0, 0.0
        else:
            ex, ey = rx / d_la, ry / d_la

        # goal distance
        p_goal = poses[-1].pose.position
        d_goal = math.hypot(p_goal.x - pose_now.x, p_goal.y - pose_now.y)

        # v_plan from local segment (i_best -> i_best+1)
        p_i = poses[i_best].pose.position
        p_ip1 = poses[i_best + 1].pose.position
        dt_plan = max(plan["dt_plan"], self._eps)
        seg_dist = math.hypot(p_ip1.x - p_i.x, p_ip1.y - p_i.y)
        v_plan = seg_dist / dt_plan

        # raw speed (schedule + P correction)
        v_raw = v_plan + self._k_p * d_la

        # corner slowdown (factor)
        v_raw *= self.turn_slowdown_factor(agent_id, i_best)

        # goal braking/stop shaping (THIS RETURNS LIMITED SPEED, not a factor)
        v_raw = self.goal_speed_limit(d_goal, self._stop_window_dist_default, a_max, v_raw)

        # clamp + accel limit
        v_raw = _clamp(v_raw, 0.0, v_max)
        v_mag = self._accel_limit(v_prev, v_raw, a_max, dt_sim)

        # final ref linear velocity (world frame)
        vx = v_mag * ex
        vy = v_mag * ey

        # ---------- omega ----------
        theta = pose_now.theta
        theta_path = self.segment_heading(agent_id, i_best)

        v_mag_now = math.hypot(vx, vy)
        if v_mag_now > self._eps:
            theta_vel = math.atan2(vy, vx)
        else:
            theta_vel = theta_path

        v_blend = self._v_blend_ratio * self._lookahead_v_nom
        lam = _clamp(v_mag_now / max(v_blend, self._eps), 0.0, 1.0)
        theta_des = self._angle_lerp(theta_path, theta_vel, lam)

        e_theta = self._wrap_pi(theta_des - theta)
        w_raw = self._k_theta * e_theta
        w_raw = _clamp(w_raw, -w_max, w_max)

        # stop window scaling (omega too)
        s_stop = 1.0
        if d_goal < self._stop_window_dist_default:
            s_stop = _clamp(d_goal / max(self._stop_window_dist_default, self._eps), 0.0, 1.0)

        w_prev = ctrl_prev.omega
        w_ref = self._ang_accel_limit(w_prev, w_raw, alpha_max, dt_sim)
        w_ref *= s_stop

        TwistType = type(ctrl_prev)
        return TwistType(vx, vy, w_ref)

    # ----------------- load plan from WorldModel -----------------
    def load_plan(self, world_model) -> None:
        active_agents = set()

        def _handle_agent(agent):
            agent_id = agent.getAgentId()
            active_agents.add(agent_id)

            ap = world_model.getAssignedPath(agent_id)
            if ap is None:
                self._plan_buffer.pop(agent_id, None)
                return

            v = ap.get("version", None)
            path = ap.get("timedPath", None)  # nav_msgs/Path
            if v is None or path is None:
                return

            prev = self._plan_buffer.get(agent_id)
            if prev is not None and int(v) <= int(prev.get("version", -1)):
                return

            poses = getattr(path, "poses", None)
            if not poses:
                self._plan_buffer.pop(agent_id, None)
                return

            t0 = _stamp_to_sec(getattr(getattr(path, "header", None), "stamp", None))
            if t0 is None:
                t0 = _stamp_to_sec(getattr(getattr(poses[0], "header", None), "stamp", None))
            if t0 is None:
                t0 = 0.0

            dt_plan = _infer_dt_plan_from_pose_stamps(poses, self._dt_plan_default)

            last_i_prev = int(prev.get("last_i", 0)) if prev else 0
            N = len(poses)
            last_i_prev = max(0, min(last_i_prev, N - 1))

            self._plan_buffer[agent_id] = {
                "version": int(v),
                "t0": float(t0),
                "dt_plan": float(dt_plan),
                "last_i": int(last_i_prev),
                "frame_id": getattr(getattr(path, "header", None), "frame_id", ""),
                "poses": poses,
                "N": N,
            }

        world_model.forEachAgent(_handle_agent)

        for aid in list(self._plan_buffer.keys()):
            if aid not in active_agents:
                self._plan_buffer.pop(aid, None)


def main():
    rclpy.init(args = None)
    path_follower = PathFollower()
    rclpy.spin(path_follower)
    rclpy.shutdown()

if __name__ == "__main__":
    main()