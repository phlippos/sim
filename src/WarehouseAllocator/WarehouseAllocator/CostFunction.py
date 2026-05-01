import math


class CostFunction:
    def __init__(
        self,
        w_distance: float = 1.0,
        w_queue_delay: float = 0.5,
        w_lateness: float = 0.8,
        w_battery: float = 0.3,
    ):
        self.w_distance = w_distance
        self.w_queue_delay = w_queue_delay
        self.w_lateness = w_lateness
        self.w_battery = w_battery

    def compute(self, agent, order) -> float:
        return (
            self._distance(agent, order) * self.w_distance
            + self._queue_delay(agent, order) * self.w_queue_delay
            + self._lateness(agent, order) * self.w_lateness
            + self._battery(agent, order) * self.w_battery
        )

    def _distance(self, agent, order) -> float:
        dx = agent.pose.x - order.pick.pose.position.x
        dy = agent.pose.y - order.pick.pose.position.y
        return math.sqrt(dx * dx + dy * dy)

    def _queue_delay(self, agent, order) -> float:
        # Stub: no queue data available yet
        return 0.0

    def _lateness(self, agent, order) -> float:
        # Stub: lateness estimation not yet implemented
        return 0.0

    def _battery(self, agent, order) -> float:
        # AgentState has no battery_pct field; stub returns 0.0
        return 0.0
