"""
OrcaNode — external ORCA local controller for one agent.

shadow mode: publishes /orca/<agent_id>/debug only (no cmd_vel).
active  mode: also publishes /agents/agent<agent_id>/cmd_vel.

Launch one instance per agent:
  ros2 run local_controller_orca orca_node \
    --ros-args -p agent_id:=agent_0 -p control_mode:=shadow
"""

from __future__ import annotations

import math
import time
from typing import Optional

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry, Path

from warehouse_msgs.msg import AgentsStateArray, OrcaDebug, OrcaNeighbor

from .neighbor_index import NeighborIndex
from .orca_solver import (
    AgentState2D,
    build_orca_plane,
    compute_ttc,
    solve_lp,
)

_PATH_STALE_SEC_DEFAULT = 3.0  # fallback; overridden by ROS param path_stale_sec
_ARRIVE_DIST = 0.1             # metres — close enough to a waypoint to advance


class OrcaNode(Node):

    def __init__(self) -> None:
        super().__init__("orca_node")

        # ── Parameters ────────────────────────────────────────────────────────
        self.declare_parameter("agent_id", "agent_0")
        self.declare_parameter("radius", 0.3)
        self.declare_parameter("tau", 2.0)
        self.declare_parameter("k_neighbors", 8)
        self.declare_parameter("max_speed", 1.5)
        self.declare_parameter("neighbor_dist", 4.0)
        self.declare_parameter("safety_buffer", 0.05)
        self.declare_parameter("bias_lambda", 0.3)
        self.declare_parameter("control_mode", "shadow")
        self.declare_parameter("path_stale_sec", _PATH_STALE_SEC_DEFAULT)

        self._agent_id: str = self.get_parameter("agent_id").value
        self._radius: float = self.get_parameter("radius").value
        self._tau: float = self.get_parameter("tau").value
        self._k_neighbors: int = self.get_parameter("k_neighbors").value
        self._max_speed: float = self.get_parameter("max_speed").value
        self._neighbor_dist: float = self.get_parameter("neighbor_dist").value
        self._safety_buffer: float = self.get_parameter("safety_buffer").value
        self._bias_lambda: float = self.get_parameter("bias_lambda").value
        self._control_mode: str = self.get_parameter("control_mode").value
        self._path_stale_sec: float = self.get_parameter("path_stale_sec").value

        if self._control_mode not in ("shadow", "active"):
            self.get_logger().warn(
                f"[OrcaNode] Unknown control_mode '{self._control_mode}' — defaulting to shadow"
            )
            self._control_mode = "shadow"

        self.get_logger().info(
            f"[OrcaNode] agent={self._agent_id} mode={self._control_mode} "
            f"tau={self._tau} lambda={self._bias_lambda}"
        )

        # ── State ─────────────────────────────────────────────────────────────
        self._neighbor_index = NeighborIndex(cell_size=max(self._neighbor_dist / 2.0, 1.0))
        self._own_state: Optional[AgentState2D] = None
        self._path: Optional[Path] = None
        self._path_wall_t: float = 0.0
        self._wp_idx: int = 0
        self._sim_t: float = 0.0

        # ── Subscriptions ──────────────────────────────────────────────────────
        self.create_subscription(
            AgentsStateArray,
            "/world/agents_state",
            self._on_agents_state,
            10,
        )
        self.create_subscription(
            Path,
            f"/agents/{self._agent_id}/path",
            self._on_path,
            10,
        )
        self.create_subscription(
            Odometry,
            f"/agents/{self._agent_id}/odom",
            self._on_odom,
            10,
        )

        # ── Publishers ─────────────────────────────────────────────────────────
        self._debug_pub = self.create_publisher(
            OrcaDebug,
            f"/orca/{self._agent_id}/debug",
            10,
        )
        self._cmd_pub = self.create_publisher(
            Twist,
            f"/agents/{self._agent_id}/cmd_vel",
            10,
        ) if self._control_mode == "active" else None

    # ------------------------------------------------------------------ #
    # Subscriptions
    # ------------------------------------------------------------------ #

    def _on_agents_state(self, msg: AgentsStateArray) -> None:
        self._sim_t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9

        all_states: list[AgentState2D] = []
        self._own_state = None

        for s in msg.states:
            speed = math.hypot(s.v_xy.x, s.v_xy.y)
            state = AgentState2D(
                agent_id=f"agent_{s.agent_id}",
                px=s.pose.x,
                py=s.pose.y,
                vx=s.v_xy.x,
                vy=s.v_xy.y,
                radius=self._radius,
                max_speed=self._max_speed,
            )
            all_states.append(state)
            if f"agent_{s.agent_id}" == self._agent_id:
                self._own_state = state

        # NeighborIndex includes own agent — caller filters by id
        self._neighbor_index.update(all_states)

        # Trigger a control step each time we get a fresh world snapshot
        if self._own_state is not None:
            self._step()

    def _on_path(self, msg: Path) -> None:
        self._path = msg
        self._path_wall_t = time.monotonic()
        self._wp_idx = 0

    def _on_odom(self, msg: Odometry) -> None:
        # Secondary own-state source; NeighborIndex already has it from agents_state.
        # We use agents_state primarily; odom is kept for future use.
        pass

    # ------------------------------------------------------------------ #
    # Control step
    # ------------------------------------------------------------------ #

    def _step(self) -> None:
        own = self._own_state
        assert own is not None

        # ── 1. Compute v_pref from path ───────────────────────────────────────
        pref_vx, pref_vy = self._compute_v_pref(own)

        # ── 2. Collect neighbors ──────────────────────────────────────────────
        candidates = self._neighbor_index.query(own.px, own.py, self._neighbor_dist)
        neighbors = [
            a for a in candidates
            if a.agent_id != own.agent_id
        ][: self._k_neighbors]

        # ── 3. Build ORCA half-planes ─────────────────────────────────────────
        planes = []
        for nb in neighbors:
            plane = build_orca_plane(own, nb, self._tau, self._safety_buffer)
            if plane is not None:
                planes.append(plane)

        # ── 4. Compute v_orca ─────────────────────────────────────────────────
        if planes:
            orca_vx, orca_vy = solve_lp(planes, pref_vx, pref_vy, self._max_speed)
        else:
            orca_vx, orca_vy = pref_vx, pref_vy

        # ── 5. Compute min_ttc and min_dist ───────────────────────────────────
        min_ttc = math.inf
        min_dist = math.inf
        combined_r = self._radius * 2.0 + self._safety_buffer

        for nb in neighbors:
            d = math.hypot(nb.px - own.px, nb.py - own.py) - combined_r
            if d < min_dist:
                min_dist = d
            ttc = compute_ttc(
                own.px, own.py, own.vx, own.vy,
                nb.px, nb.py, nb.vx, nb.vy,
                combined_r,
            )
            if ttc < min_ttc:
                min_ttc = ttc

        # ── 6. TTC safety gate ────────────────────────────────────────────────
        # Only engage ORCA if there is an imminent collision risk.
        if neighbors and (min_ttc < self._tau or min_dist < self._radius):
            gate_vx, gate_vy = orca_vx, orca_vy
        else:
            gate_vx, gate_vy = pref_vx, pref_vy

        # ── 7. Blend ──────────────────────────────────────────────────────────
        lam = self._bias_lambda
        safe_vx = (1.0 - lam) * gate_vx + lam * pref_vx
        safe_vy = (1.0 - lam) * gate_vy + lam * pref_vy

        # ── 8. Shadow validation log (see Task 9) ─────────────────────────────
        self._log_shadow_validation(
            own, neighbors, pref_vx, pref_vy, orca_vx, orca_vy, min_ttc
        )

        # ── 9. Build OrcaDebug message ────────────────────────────────────────
        debug_msg = OrcaDebug()
        debug_msg.agent_id = self._agent_id
        debug_msg.v_pref_x = float(pref_vx)
        debug_msg.v_pref_y = float(pref_vy)
        debug_msg.v_orca_x = float(orca_vx)
        debug_msg.v_orca_y = float(orca_vy)
        debug_msg.v_safe_x = float(safe_vx)
        debug_msg.v_safe_y = float(safe_vy)
        debug_msg.min_ttc = float(min(min_ttc, 9999.0))

        for nb in neighbors:
            nb_msg = OrcaNeighbor()
            nb_msg.neighbor_id = nb.agent_id
            nb_msg.rel_px = float(nb.px - own.px)
            nb_msg.rel_py = float(nb.py - own.py)
            nb_msg.rel_vx = float(nb.vx - own.vx)
            nb_msg.rel_vy = float(nb.vy - own.vy)
            nb_msg.ttc = float(min(
                compute_ttc(own.px, own.py, own.vx, own.vy,
                            nb.px, nb.py, nb.vx, nb.vy, combined_r),
                9999.0
            ))
            debug_msg.active_neighbors.append(nb_msg)

        self._debug_pub.publish(debug_msg)

        # ── 10. Publish cmd_vel if active mode ────────────────────────────────
        if self._control_mode == "active" and self._cmd_pub is not None:
            cmd = Twist()
            cmd.linear.x = safe_vx
            cmd.linear.y = safe_vy
            cmd.angular.z = 0.0  # heading managed by WorldServer PathFollower
            self._cmd_pub.publish(cmd)

    # ------------------------------------------------------------------ #
    # Path follower (simple closest-waypoint tracker)
    # ------------------------------------------------------------------ #

    def _compute_v_pref(self, own: AgentState2D) -> tuple[float, float]:
        """Return (vx, vy) toward the next path waypoint at max_speed, or zero."""
        # Check for stale or missing path
        path_stale = (time.monotonic() - self._path_wall_t) > self._path_stale_sec
        if self._path is None or path_stale or not self._path.poses:
            return (0.0, 0.0)

        poses = self._path.poses

        # Advance waypoint index while close enough
        while self._wp_idx < len(poses) - 1:
            wp = poses[self._wp_idx].pose.position
            dx = wp.x - own.px
            dy = wp.y - own.py
            if math.hypot(dx, dy) < _ARRIVE_DIST:
                self._wp_idx += 1
            else:
                break

        # Goal reached
        if self._wp_idx >= len(poses):
            return (0.0, 0.0)

        target = poses[self._wp_idx].pose.position
        dx = target.x - own.px
        dy = target.y - own.py
        dist = math.hypot(dx, dy)

        if dist < 1e-3:
            return (0.0, 0.0)

        speed = min(self._max_speed, dist * 2.0)  # slow down when close
        return (dx / dist * speed, dy / dist * speed)

    # ------------------------------------------------------------------ #
    # Shadow validation (Task 9)
    # ------------------------------------------------------------------ #

    def _log_shadow_validation(
        self,
        own: AgentState2D,
        neighbors,
        pref_vx: float,
        pref_vy: float,
        orca_vx: float,
        orca_vy: float,
        min_ttc_orca: float,
    ) -> None:
        if not neighbors:
            return

        combined_r = self._radius * 2.0 + self._safety_buffer
        min_ttc_pref = math.inf
        for nb in neighbors:
            ttc = compute_ttc(
                own.px, own.py, pref_vx, pref_vy,
                nb.px, nb.py, nb.vx, nb.vy,
                combined_r,
            )
            if ttc < min_ttc_pref:
                min_ttc_pref = ttc

        self.get_logger().debug(
            f"[shadow] agent={self._agent_id} "
            f"min_ttc_with_orca={min(min_ttc_orca, 9999.0):.3f}s "
            f"min_ttc_pref_only={min(min_ttc_pref, 9999.0):.3f}s "
            f"delta={min(min_ttc_orca, 9999.0) - min(min_ttc_pref, 9999.0):+.3f}s"
        )


def main(args=None) -> None:
    rclpy.init(args=args)
    node = OrcaNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass
