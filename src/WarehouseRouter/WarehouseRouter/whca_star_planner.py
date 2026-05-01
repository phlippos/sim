import heapq
import logging

from warehouse_msgs.msg import GridCell

from .conflict_detector import ConflictDetector

_DIRECTIONS = [(1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)]  # 4-connected + wait

logger = logging.getLogger(__name__)


class WHCAStarPlanner:

    def __init__(self, horizon_k: int = 30, max_retries: int = 3):
        self.horizon_k = horizon_k
        self.max_retries = max_retries

    def plan(self, agent_id: str, start: GridCell, goal: GridCell,
             t0_slot: int, occupied_map, reservation_fn,
             heuristic, priority: float):
        """
        Windowed cooperative A* (WHCA*).

        Returns list[GridCell] (length <= horizon_k) or None if no path found.
        reservation_fn(agent_id, cells, t_start) -> (can_reserve, conflicts).
        """
        result = self._astar(agent_id, start, goal, t0_slot,
                             occupied_map, reservation_fn, heuristic)
        if result is not None:
            return result

        for retry in range(self.max_retries):
            result = self._astar(agent_id, start, goal, t0_slot + retry + 1,
                                 occupied_map, reservation_fn, heuristic)
            if result is not None:
                return result

        logger.warning(
            '[whca] agent=%s no path found in horizon_k=%d',
            agent_id, self.horizon_k)
        return None

    def _astar(self, agent_id: str, start: GridCell, goal: GridCell,
               t0_slot: int, occupied_map, reservation_fn, heuristic):
        width = occupied_map.info.width
        height = occupied_map.info.height
        data = occupied_map.data

        def occ(x, y):
            if x < 0 or x >= width or y < 0 or y >= height:
                return 100
            return data[y * width + x]

        h0 = heuristic.estimate(start, goal, 0)
        # heap entry: (f, g, tie_breaker, x, y, t, path_tuples)
        counter = 0
        open_set = [(h0, 0, counter, start.x, start.y, t0_slot,
                     ((start.x, start.y),))]
        visited = set()

        while open_set:
            f, g, _, x, y, t, path = heapq.heappop(open_set)

            state = (x, y, t)
            if state in visited:
                continue
            visited.add(state)

            if x == goal.x and y == goal.y:
                return _tuples_to_cells(path)

            for dx, dy in _DIRECTIONS:
                nx, ny = x + dx, y + dy
                nt = t + 1

                if occ(nx, ny) > 50:
                    continue
                if nt >= t0_slot + self.horizon_k:
                    continue
                if (nx, ny, nt) in visited:
                    continue

                next_cell = GridCell(x=nx, y=ny)
                conflicts = ConflictDetector.dry_run(
                    agent_id, [next_cell], nt, reservation_fn)
                if conflicts:
                    continue

                ng = g + 1
                rel_t = nt - t0_slot
                nf = ng + heuristic.estimate(next_cell, goal, rel_t)
                counter += 1
                heapq.heappush(
                    open_set,
                    (nf, ng, counter, nx, ny, nt, path + ((nx, ny),)))

        return None


def _tuples_to_cells(path_tuples):
    cells = []
    for px, py in path_tuples:
        c = GridCell()
        c.x = px
        c.y = py
        cells.append(c)
    return cells
