"""
PathFollower  –  waypoint-by-waypoint path tracker.

Simple and reliable for single-cell corridors:
  1. Move toward current target waypoint
  2. When close enough, advance to next waypoint
  3. If next waypoint is at same position → STOP, TURN, then advance
  4. At end of path → stop

No time-based indexing. No lookahead. No slack windows.
Just spatial progression with explicit stop-and-turn.
"""

import rclpy
from rclpy.node import Node
import math
from statistics import median
from geometry_msgs.msg import TwistStamped
from builtin_interfaces.msg import Time as TimeMsg
from GridMap import GridMap


# ── Helpers ──

def _float_to_time_msg(t: float) -> TimeMsg:
    sec = int(math.floor(t))
    nanosec = int((t - sec) * 1e9)
    nanosec = max(0, min(nanosec, 999_999_999))
    msg = TimeMsg()
    msg.sec = sec
    msg.nanosec = nanosec
    return msg

def _clamp(x, lo, hi):
    return max(lo, min(hi, x))

def _stamp_to_sec(stamp):
    if stamp is None:
        return None
    sec = getattr(stamp, "sec", None)
    nsec = getattr(stamp, "nanosec", None)
    if sec is None or nsec is None:
        return None
    return float(sec) + float(nsec) * 1e-9

def _infer_dt_plan_from_pose_stamps(poses, fallback):
    if not poses or len(poses) < 2:
        return fallback
    ts = []
    for ps in poses:
        t = _stamp_to_sec(getattr(getattr(ps, "header", None), "stamp", None))
        if t is not None:
            ts.append(t)
    if len(ts) < 2:
        return fallback
    dts = [ts[i+1] - ts[i] for i in range(len(ts)-1)]
    dts = [d for d in dts if d > 0.0]
    return median(dts) if dts else fallback

def _pose_yaw(pose_stamped):
    """Extract yaw from stored orientation quaternion."""
    ori = pose_stamped.pose.orientation
    return math.atan2(2.0 * ori.z * ori.w, 1.0 - 2.0 * ori.z * ori.z)

def _wp_pos(poses, i):
    """Get (x, y) of waypoint i."""
    p = poses[i].pose.position
    return (p.x, p.y)

def _wp_dist(poses, i, j):
    """Distance between waypoint i and j."""
    ax, ay = _wp_pos(poses, i)
    bx, by = _wp_pos(poses, j)
    return math.hypot(bx - ax, by - ay)


class PathFollower(Node):
    def __init__(self, gridMap: GridMap):
        super().__init__("PathFollowerHelperNode")
        self._grid = gridMap
        self._plan_buffer: dict = {}       # agent_id → plan dict

        # ── Tuning ──
        self._dt_plan_default: float = 0.2
        self._eps: float = 1e-9
        self._dt_sim_default: float = 0.1

        # Speed
        self._cruise_speed: float = 0.5    # m/s nominal cruising speed
        self._k_p: float = 1.0             # P-gain: how hard to chase waypoint
        self._k_theta: float = 3.0         # P-gain for heading

        # Arrival thresholds
        self._arrive_dist: float = 0.08  # m: close enough to current waypoint
        self._stop_dist: float = 0.05      # m: close enough to enter stop phase
        self._yaw_tol: float = 0.15        # rad (~8°): heading aligned
        self._vel_tol: float = 0.03        # m/s: fully stopped

        # Stop zone detection
        self._same_pos_tol: float = 0.001  # m: waypoints at "same position"

        # Stop-window for final goal
        self._stop_window: float = 0.5     # m: start braking this far from goal

        # ORCA publisher
        self._orca_pub_by_agent: dict = {}
        self._orca_topic_prefix = "/orca"
        self._frame_id = "map"

        # ── Per-agent tracking state ──
        # agent_id → {
        #   "target_i": int,      current waypoint index to reach
        #   "phase": str,         "MOVE" | "BRAKE" | "TURN" | "DONE"
        #   "turn_yaw": float,    target yaw during TURN phase
        # }
        self._tracker: dict = {}

    # ─────────────────────────────
    #  Math
    # ─────────────────────────────
    def _wrap_pi(self, a):
        while a > math.pi:  a -= 2 * math.pi
        while a < -math.pi: a += 2 * math.pi
        return a

    def _accel_limit(self, v_prev, v_des, a_max, dt):
        dv = _clamp(v_des - v_prev, -a_max * dt, a_max * dt)
        return v_prev + dv

    def _ang_accel_limit(self, w_prev, w_des, alpha_max, dt):
        dw = _clamp(w_des - w_prev, -alpha_max * dt, alpha_max * dt)
        return w_prev + dw

    # ─────────────────────────────
    #  Tracker state management
    # ─────────────────────────────
    def _get_tracker(self, agent_id):
        if agent_id not in self._tracker:
            self._tracker[agent_id] = {
                "target_i": 0,
                "phase": "MOVE",
                "turn_yaw": 0.0,
            }
        return self._tracker[agent_id]

    def _is_stop_zone_ahead(self, poses, N, i):
        """
        Check if waypoint i and i+1 are at the same position.
        If yes, this is a stop zone: agent must stop here and turn.
        Returns (True, target_yaw) or (False, 0).
        """
        if i + 1 >= N:
            return False, 0.0

        ax, ay = _wp_pos(poses, i)
        bx, by = _wp_pos(poses, i + 1)

        if math.hypot(bx - ax, by - ay) < self._same_pos_tol:
            # Find the end of the stop zone and get departure yaw
            end = i + 1
            while end + 1 < N:
                cx, cy = _wp_pos(poses, end)
                dx, dy = _wp_pos(poses, end + 1)
                if math.hypot(dx - cx, dy - cy) < self._same_pos_tol:
                    end += 1
                else:
                    break
            target_yaw = _pose_yaw(poses[end])
            return True, target_yaw

        return False, 0.0

    def _skip_stop_zone(self, poses, N, i):
        """
        From waypoint i (which is in a stop zone), find the first
        waypoint AFTER the stop zone (different position).
        """
        while i + 1 < N:
            ax, ay = _wp_pos(poses, i)
            bx, by = _wp_pos(poses, i + 1)
            if math.hypot(bx - ax, by - ay) < self._same_pos_tol:
                i += 1
            else:
                return i + 1
        return i

    # ─────────────────────────────
    #  MAIN: compute control
    # ─────────────────────────────
    def compute_ref_control(self, agent, current_t, dt_sim=None):
        agent_id = agent.getAgentId()
        plan = self._plan_buffer.get(agent_id)

        TwistType = type(agent.getControl())
        ZERO = TwistType(0.0, 0.0, 0.0)

        if not plan:
            return ZERO

        dt_sim = self._dt_sim_default if dt_sim is None else float(dt_sim)

        poses = plan["poses"]
        N = plan["N"]
        if N <= 0:
            return ZERO

        pose_now = agent.getPose()
        ctrl_prev = agent.getControl()
        v_prev = math.hypot(ctrl_prev.wx, ctrl_prev.wy)

        v_max = agent.getLimSpeed()
        a_max = agent.getLimAccel()
        w_max = agent.getLimTurn()
        alpha_max = agent.getAlphaMax()

        tr = self._get_tracker(agent_id)
        target_i = tr["target_i"]
        phase = tr["phase"]
        # Clamp target_i
        target_i = _clamp(target_i, 0, N - 1)
        # ════════════════════════════════
        #  PHASE: DONE (end of path)
        # ════════════════════════════════
        if phase == "DONE":
            return ZERO

        # Current target waypoint position
        tx, ty = _wp_pos(poses, target_i)
        dx = tx - pose_now.x
        dy = ty - pose_now.y
        dist = math.hypot(dx, dy)

        # ════════════════════════════════
        #  PHASE: BRAKE (decelerating to zero at stop zone)
        # ════════════════════════════════
        if phase == "BRAKE":
            if v_prev < self._vel_tol:
                # Fully stopped → enter TURN
                tr["phase"] = "TURN"
                return ZERO
            # Continue braking
            v_new = self._accel_limit(v_prev, 0.0, a_max, dt_sim)
            if v_prev > self._eps:
                ex = ctrl_prev.wx / v_prev
                ey = ctrl_prev.wy / v_prev
                return TwistType(v_new * ex, v_new * ey, 0.0)
            return ZERO

        # ════════════════════════════════
        #  PHASE: TURN (rotating in place)
        # ════════════════════════════════
        if phase == "TURN":
            target_yaw = tr["turn_yaw"]
            yaw_err = self._wrap_pi(target_yaw - pose_now.theta)

            if abs(yaw_err) < self._yaw_tol:
                # Aligned → skip past stop zone, resume MOVE
                next_i = self._skip_stop_zone(poses, N, target_i)
                tr["target_i"] = next_i
                tr["phase"] = "MOVE"
                return ZERO

            # Rotate in place
            w_des = self._k_theta * yaw_err
            w_des = _clamp(w_des, -w_max, w_max)
            w_out = self._ang_accel_limit(ctrl_prev.omega, w_des, alpha_max, dt_sim)
            return TwistType(0.0, 0.0, w_out)

        # ════════════════════════════════
        #  PHASE: MOVE (normal movement)
        # ════════════════════════════════

        # Check if arrived at current target waypoint
        gx, gy = _wp_pos(poses, N - 1)
        d_goal = math.hypot(gx - pose_now.x, gy - pose_now.y)
        if d_goal < self._arrive_dist:
            tr["phase"] = "DONE"
            return ZERO

        # Check if arrived at current target waypoint
        if dist < self._arrive_dist:
            # Check if this is a stop zone
            is_stop, turn_yaw = self._is_stop_zone_ahead(poses, N, target_i)

            if is_stop:
                tr["phase"] = "BRAKE"
                tr["turn_yaw"] = turn_yaw
                v_new = self._accel_limit(v_prev, 0.0, a_max, dt_sim)
                if v_prev > self._eps:
                    ex = ctrl_prev.wx / v_prev
                    ey = ctrl_prev.wy / v_prev
                    return TwistType(v_new * ex, v_new * ey, 0.0)
                return ZERO

            # ── Last waypoint reached ──
            if target_i >= N - 1:
                tr["phase"] = "DONE"
                return ZERO

            # ── Normal: advance ──
            tr["target_i"] = target_i + 1
            target_i = tr["target_i"]

            tx, ty = _wp_pos(poses, target_i)
            dx = tx - pose_now.x
            dy = ty - pose_now.y
            dist = math.hypot(dx, dy)

        # ── Compute velocity toward target ──

        if dist < self._eps:
            return ZERO

        # Unit direction toward target
        ex = dx / dist
        ey = dy / dist

        # Desired speed
        v_des = self._cruise_speed

        # P-correction: further behind → faster
        v_des += self._k_p * dist

        # ── Check for upcoming stop zone: pre-brake ──
        # Scan forward from target_i for a stop zone within a few waypoints
        scan_limit = min(target_i + 5, N)
        for j in range(target_i, scan_limit - 1):
            jx, jy = _wp_pos(poses, j)
            kx, ky = _wp_pos(poses, j + 1)
            if math.hypot(kx - jx, ky - jy) < self._same_pos_tol:
                # Stop zone found at waypoint j
                # Distance from agent to that stop zone
                d_to_stop = math.hypot(jx - pose_now.x, jy - pose_now.y)
                # Kinematic brake: v = sqrt(2 * a * d)
                v_brake = math.sqrt(max(0.0, 2.0 * a_max * d_to_stop))
                v_des = min(v_des, v_brake)
                break

        # Final goal braking
        gx, gy = _wp_pos(poses, N - 1)
        d_goal = math.hypot(gx - pose_now.x, gy - pose_now.y)
        if d_goal < self._stop_window:
            v_goal = math.sqrt(max(0.0, 2.0 * a_max * d_goal))
            v_des = min(v_des, v_goal)

        # Clamp + accel limit
        v_des = _clamp(v_des, 0.0, v_max)
        v_mag = self._accel_limit(v_prev, v_des, a_max, dt_sim)

        vx = v_mag * ex
        vy = v_mag * ey

        # ── Heading: face direction of movement ──
        theta = pose_now.theta
        theta_des = math.atan2(ey, ex)
        e_theta = self._wrap_pi(theta_des - theta)
        w_des = self._k_theta * e_theta
        w_des = _clamp(w_des, -w_max, w_max)
        w_out = self._ang_accel_limit(ctrl_prev.omega, w_des, alpha_max, dt_sim)
        return TwistType(vx, vy, w_out)

    # ─────────────────────────────
    #  Publishers
    # ─────────────────────────────
    def _get_orca_pub(self, agent_id):
        pub = self._orca_pub_by_agent.get(agent_id)
        if pub is None:
            topic = f"{self._orca_topic_prefix}/agent{agent_id}/preferred_velocity"
            pub = self.create_publisher(TwistStamped, topic, 10)
            self._orca_pub_by_agent[agent_id] = pub
        return pub

    def publish_for_orca(self, agent, current_t, dt_sim):
        agent_id = agent.getAgentId()
        vx, vy, w = self.compute_ref_control(agent, current_t, dt_sim)

        TwistType = type(agent.getControl())
        agent.setControl(TwistType(vx, vy, w), now=current_t)
        msg = TwistStamped()
        msg.header.stamp = _float_to_time_msg(current_t)
        msg.header.frame_id = self._frame_id
        msg.twist.linear.x = float(vx)
        msg.twist.linear.y = float(vy)
        msg.twist.linear.z = 0.0
        msg.twist.angular.x = 0.0
        msg.twist.angular.y = 0.0
        msg.twist.angular.z = float(w)

        pub = self._get_orca_pub(agent_id)
        pub.publish(msg)

    def publish_all_for_orca(self, world_model, current_t, dt_sim):
        self.load_plan(world_model)
        def _pub(agent):
            if agent.getAgentId() in self._plan_buffer:
                self.publish_for_orca(agent, current_t, dt_sim)
        world_model.forEachAgent(_pub)
        
    def computeAllPreferred(self, world_model, current_t, dt_sim):
        """Return preferred velocities without writing to agent."""
        self.load_plan(world_model)
        preferred = {}

        def _compute(agent):
            aid = agent.getAgentId()
            if aid in self._plan_buffer:
                result = self.compute_ref_control(agent, current_t, dt_sim)
                # compute_ref_control returns a Twist (wx, wy, omega)
                preferred[aid] = (float(result.wx), float(result.wy), float(result.omega))

        world_model.forEachAgent(_compute)
        return preferred
    # ─────────────────────────────
    #  Plan loading
    # ─────────────────────────────
    def load_plan(self, world_model):
        active_agents = set()

        def _handle_agent(agent):
            agent_id = agent.getAgentId()
            active_agents.add(agent_id)

            ap = world_model.getAssignedPath(agent_id)
            if ap is None:
                self._plan_buffer.pop(agent_id, None)
                self._tracker.pop(agent_id, None)
                return

            v = ap.get("version", None)
            path = ap.get("timedPath", None)
            if v is None or path is None:
                return

            prev = self._plan_buffer.get(agent_id)
            if prev is not None and int(v) <= int(prev.get("version", -1)):
                return  # same or older plan, skip

            poses = getattr(path, "poses", None)
            if not poses:
                self._plan_buffer.pop(agent_id, None)
                self._tracker.pop(agent_id, None)
                return

            t0 = _stamp_to_sec(getattr(getattr(path, "header", None), "stamp", None))
            if t0 is None:
                t0 = _stamp_to_sec(getattr(getattr(poses[0], "header", None), "stamp", None))
            if t0 is None:
                t0 = 0.0

            dt_plan = _infer_dt_plan_from_pose_stamps(poses, self._dt_plan_default)
            N = len(poses)

            self._plan_buffer[agent_id] = {
                "version": int(v),
                "t0": float(t0),
                "dt_plan": float(dt_plan),
                "last_i": 0,
                "frame_id": getattr(getattr(path, "header", None), "frame_id", ""),
                "poses": poses,
                "N": N,
            }

            # New plan → find first un-passed waypoint so replans don't
            # send the agent backward toward a waypoint it already passed.
            pose_now = agent.getPose()
            target_i = 0
            while target_i < N - 1:
                tx, ty = _wp_pos(poses, target_i)
                tx_next, ty_next = _wp_pos(poses, target_i + 1)
                pdx = tx_next - tx
                pdy = ty_next - ty
                # Stop zone (duplicate position): never skip this waypoint.
                if abs(pdx) < self._same_pos_tol and abs(pdy) < self._same_pos_tol:
                    break
                adx = pose_now.x - tx
                ady = pose_now.y - ty
                # Agent is past this waypoint in path direction → advance.
                if pdx * adx + pdy * ady > 0:
                    target_i += 1
                else:
                    break
            self._tracker[agent_id] = {
                "target_i": min(target_i, N - 1),
                "phase": "MOVE",
                "turn_yaw": 0.0,
            }

        world_model.forEachAgent(_handle_agent)

        for aid in list(self._plan_buffer.keys()):
            if aid not in active_agents:
                self._plan_buffer.pop(aid, None)
                self._tracker.pop(aid, None)


def main():
    rclpy.init(args=None)
    pf = PathFollower(GridMap())
    rclpy.spin(pf)
    rclpy.shutdown()

if __name__ == "__main__":
    main()