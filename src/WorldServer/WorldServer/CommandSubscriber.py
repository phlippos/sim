import time
from collections import namedtuple

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

_CMD_AGE_LIMIT = 0.5  # seconds — stale threshold

_Stamped = namedtuple("_Stamped", ["wall_t", "wx", "wy", "omega"])


class CommandSubscriber(Node):
    """
    Subscribes to /agents/<id>/cmd_vel for any registered agent.

    Thread-safe: callbacks fire on the executor thread; reads happen on the
    tick thread.  Because Python GIL protects dict item assignment/lookup,
    the simple dict update is safe without a lock.

    Usage
    -----
    cs = CommandSubscriber()
    cs.register_agent("agent_0")
    ...
    # In the tick loop, after computing internal preferred velocities:
    overrides = cs.get_all_commands(current_sim_t)
    for aid, (wx, wy, omega) in overrides.items():
        preferred[aid] = (wx, wy, omega)
    """

    def __init__(self):
        super().__init__("CommandSubscriberNode")
        # agent_id -> _Stamped | None
        self._latest: dict[str, _Stamped | None] = {}
        # agent_id -> subscription handle (kept alive to avoid GC)
        self._subs: dict[str, object] = {}

    # ------------------------------------------------------------------ #
    # Registration
    # ------------------------------------------------------------------ #

    def register_agent(self, agent_id: str) -> None:
        """Create a /agents/<agent_id>/cmd_vel subscription if not already done."""
        if agent_id in self._subs:
            return
        self._latest[agent_id] = None
        topic = f"/agents/agent{agent_id}/cmd_vel"
        sub = self.create_subscription(
            Twist,
            topic,
            lambda msg, aid=agent_id: self._on_cmd(aid, msg),
            10,
        )
        self._subs[agent_id] = sub
        self.get_logger().info(f"[CommandSubscriber] subscribed {topic}")

    # ------------------------------------------------------------------ #
    # Callbacks
    # ------------------------------------------------------------------ #

    def _on_cmd(self, agent_id: str, msg: Twist) -> None:
        self._latest[agent_id] = _Stamped(
            wall_t=time.monotonic(),
            wx=float(msg.linear.x),
            wy=float(msg.linear.y),
            omega=float(msg.angular.z),
        )

    # ------------------------------------------------------------------ #
    # Query
    # ------------------------------------------------------------------ #

    def get_command(self, agent_id: str) -> tuple[float, float, float] | None:
        """
        Returns (wx, wy, omega) if a fresh command exists for this agent.
        Returns (0, 0, 0) if a command was received but has aged out (> 0.5 s).
        Returns None if the agent was never registered or no command ever received.
        """
        stamped = self._latest.get(agent_id)
        if stamped is None:
            return None
        age = time.monotonic() - stamped.wall_t
        if age <= _CMD_AGE_LIMIT:
            return (stamped.wx, stamped.wy, stamped.omega)
        # Stale — zero out to stop agent safely
        self.get_logger().warn(
            f"[CommandSubscriber] cmd_vel for {agent_id} aged {age:.2f}s — zeroing",
            throttle_duration_sec=2.0,
        )
        return (0.0, 0.0, 0.0)

    def get_all_commands(self) -> dict[str, tuple[float, float, float]]:
        """
        Returns override entries for all agents that have received at least
        one external command (fresh or zeroed-on-timeout).
        Agents that were never contacted are absent from the result.
        """
        result = {}
        for aid in list(self._latest.keys()):
            cmd = self.get_command(aid)
            if cmd is not None:
                result[aid] = cmd
        return result
