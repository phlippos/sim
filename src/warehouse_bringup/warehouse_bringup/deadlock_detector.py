"""
DeadlockDetector — detects agents that have been BLOCKED for longer than
blocked_timeout_s and publishes a /telemetry/deadlock_event notification.
Detection only; no resolution.
"""

from __future__ import annotations

import threading
from typing import Dict, Tuple

import rclpy
from rclpy.node import Node

from std_msgs.msg import String
from warehouse_msgs.msg import AgentsStateArray


class DeadlockDetector(Node):

    def __init__(self):
        super().__init__('deadlock_detector')

        self.declare_parameter('blocked_timeout_s', 10.0)
        self.declare_parameter('check_interval_s', 2.0)

        self._timeout = self.get_parameter('blocked_timeout_s').value
        self._interval = self.get_parameter('check_interval_s').value

        self._lock = threading.Lock()
        # agent_id → wall time when blocking started (monotonic)
        self._blocked_since: Dict[str, float] = {}
        # agent_id → (x, y) at last seen
        self._agent_pos: Dict[str, Tuple[float, float]] = {}
        # agents that have already fired a deadlock event (to avoid spam)
        self._reported: set = set()

        self._state_sub = self.create_subscription(
            AgentsStateArray, '/world/agents_state',
            self._on_agents_state, 10)

        self._deadlock_pub = self.create_publisher(
            String, '/telemetry/deadlock_event', 10)

        self.create_timer(self._interval, self._check)

        self.get_logger().info(
            f'DeadlockDetector ready '
            f'(timeout={self._timeout}s, interval={self._interval}s)')

    # ══════════════════════════════════════════════════════════════════════════

    def _on_agents_state(self, msg: AgentsStateArray):
        import time
        now = time.monotonic()
        with self._lock:
            for s in msg.states:
                aid = f'agent_{s.agent_id}'
                self._agent_pos[aid] = (s.pose.x, s.pose.y)
                if s.state == 2:  # BLOCKED
                    self._blocked_since.setdefault(aid, now)
                else:
                    self._blocked_since.pop(aid, None)
                    self._reported.discard(aid)

    def _check(self):
        import time
        now = time.monotonic()
        with self._lock:
            snapshot = dict(self._blocked_since)
            pos_snap = dict(self._agent_pos)
            already = set(self._reported)

        for aid, t_start in snapshot.items():
            dt = now - t_start
            if dt > self._timeout and aid not in already:
                x, y = pos_snap.get(aid, (0.0, 0.0))
                self.get_logger().error(
                    f'[deadlock] agent={aid} blocked for {dt:.1f}s '
                    f'at ({x:.2f},{y:.2f})')
                msg = String()
                msg.data = aid
                self._deadlock_pub.publish(msg)
                with self._lock:
                    self._reported.add(aid)


def main(args=None):
    rclpy.init(args=args)
    node = DeadlockDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
