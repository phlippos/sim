from abc import ABC, abstractmethod


class AssignmentStrategy(ABC):

    @abstractmethod
    def assign(self, agents, orders, cost_fn) -> dict:
        """Return {order_id: agent_id} mapping for each assigned order."""
