import logging

import numpy as np
from scipy.optimize import linear_sum_assignment

from WarehouseAllocator.AssignmentStrategy import AssignmentStrategy

logger = logging.getLogger(__name__)


class HungarianAssignment(AssignmentStrategy):

    def assign(self, agents, orders, cost_fn) -> dict:
        n_agents = len(agents)
        n_orders = len(orders)

        if n_agents == 0 or n_orders == 0:
            return {}

        # When more orders than agents, pick the N cheapest orders per agent
        if n_orders > n_agents:
            # Build full n_agents × n_orders matrix, pick n_agents cheapest columns
            full_matrix = np.array(
                [[cost_fn.compute(a, o) for o in orders] for a in agents],
                dtype=float,
            )
            col_mins = full_matrix.min(axis=0)
            selected_cols = np.argsort(col_mins)[:n_agents]
            work_orders = [orders[c] for c in selected_cols]
            cost_matrix = full_matrix[:, selected_cols]
        else:
            work_orders = orders
            cost_matrix = np.array(
                [[cost_fn.compute(a, o) for o in work_orders] for a in agents],
                dtype=float,
            )

        logger.debug('[hungarian] cost matrix:\n%s', cost_matrix)

        row_ind, col_ind = linear_sum_assignment(cost_matrix)

        result = {}
        for r, c in zip(row_ind, col_ind):
            result[work_orders[c].order_id] = agents[r].agent_id

        return result
