from collections import deque

from warehouse_msgs.msg import GridCell


class CorridorDetector:
    """
    Detects corridor cells and groups them from a nav_msgs/OccupancyGrid.

    A cell is a corridor if it is free (value == 0) and exactly two of its
    four cardinal neighbours are also free (width-1 passage heuristic).
    Contiguous corridor cells are grouped into named corridors.
    """

    FREE = 0

    def __init__(self, occupancy_grid):
        self._grid = occupancy_grid
        info = occupancy_grid.info
        self._width = info.width
        self._height = info.height
        self._data = occupancy_grid.data
        self._corridors: dict = {}
        self._detected = False

    def detect(self) -> dict:
        """
        Return dict mapping corridor_id -> list[GridCell].

        Called once at node startup; result is cached.
        """
        if self._detected:
            return self._corridors

        corridor_cells: set = set()
        for y in range(self._height):
            for x in range(self._width):
                if not self._is_free(x, y):
                    continue
                h_nbrs = sum(1 for dx in (1, -1) if self._is_free(x + dx, y))
                v_nbrs = sum(1 for dy in (1, -1) if self._is_free(x, y + dy))
                # Strict 1-wide corridor: exactly 2 free neighbours, both on
                # the same axis (both H or both V).  L-turn cells (h=1, v=1)
                # are excluded — matches GridMap.checkIsCorridor orientation check.
                if (h_nbrs == 2 and v_nbrs == 0) or (h_nbrs == 0 and v_nbrs == 2):
                    corridor_cells.add((x, y))
                # FIX-06: 2-wide passage — 3 free neighbours, 2 collinear + 1 perp.
                elif (h_nbrs == 2 and v_nbrs == 1) or (h_nbrs == 1 and v_nbrs == 2):
                    corridor_cells.add((x, y))

        # BFS to group contiguous corridor cells
        visited: set = set()
        corridor_id = 0

        for start in corridor_cells:
            if start in visited:
                continue

            group = []
            queue = deque([start])
            visited.add(start)

            while queue:
                cx, cy = queue.popleft()
                group.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if (nx, ny) in corridor_cells and (nx, ny) not in visited:
                        visited.add((nx, ny))
                        queue.append((nx, ny))

            cells = []
            for (gx, gy) in group:
                gc = GridCell()
                gc.x = gx
                gc.y = gy
                cells.append(gc)

            self._corridors[f'corridor_{corridor_id}'] = cells
            corridor_id += 1

        self._detected = True
        return self._corridors

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _is_free(self, x: int, y: int) -> bool:
        if x < 0 or x >= self._width or y < 0 or y >= self._height:
            return False
        return self._data[y * self._width + x] == self.FREE
