import logging

from WarehouseAllocator.AssignmentStrategy import AssignmentStrategy

logger = logging.getLogger(__name__)


class GreedyAssignment(AssignmentStrategy):

    def assign(self, agents, orders, cost_fn) -> dict:
        available = list(agents)
        result = {}

        for order in orders:
            if not available:
                break
            best_agent = min(available, key=lambda a: cost_fn.compute(a, order))
            cost = cost_fn.compute(best_agent, order)
            result[order.order_id] = best_agent.agent_id
            available.remove(best_agent)
            logger.debug(
                '[greedy] order=%s -> agent=%s cost=%.3f',
                order.order_id, best_agent.agent_id, cost,
            )

        return result
