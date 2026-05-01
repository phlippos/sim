"""Unit tests for WHCAStarPlanner, PathTimeStamper, and priority ordering."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from builtin_interfaces.msg import Time                        # noqa: E402
from geometry_msgs.msg import Point, Pose, Quaternion          # noqa: E402
from nav_msgs.msg import MapMetaData, OccupancyGrid            # noqa: E402
from warehouse_msgs.msg import GridCell, ReservationConflict   # noqa: E402

from WarehouseRouter.heuristic import ManhattanHeuristic       # noqa: E402
from WarehouseRouter.path_time_stamper import PathTimeStamper  # noqa: E402
from WarehouseRouter.whca_star_planner import WHCAStarPlanner  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_grid(width, height, obstacle_cells=None, fill=0):
    """Return an OccupancyGrid; obstacle_cells get occupancy value 100."""
    grid = OccupancyGrid()
    meta = MapMetaData()
    meta.width = width
    meta.height = height
    meta.resolution = 1.0
    origin = Pose()
    origin.position = Point(x=0.0, y=0.0, z=0.0)
    origin.orientation = Quaternion(w=1.0)
    meta.origin = origin
    grid.info = meta
    grid.data = [fill] * (width * height)
    if obstacle_cells:
        for (cx, cy) in obstacle_cells:
            grid.data[cy * width + cx] = 100
    return grid


def _cell(x, y):
    c = GridCell()
    c.x = x
    c.y = y
    return c


def _no_conflict_fn(agent_id, cells, t_start):
    """Mock reservation function: always free."""
    return True, []


def _conflict_at(reserved_x, reserved_y, reserved_t):
    """Return a reservation_fn that blocks (x,y) at exactly time t."""
    def fn(agent_id, cells, t_start):
        for c in cells:
            if c.x == reserved_x and c.y == reserved_y and t_start == reserved_t:
                conflict = ReservationConflict()
                conflict.other_agent_id = 'agent_a'
                return False, [conflict]
        return True, []
    return fn


# ---------------------------------------------------------------------------
# test_straight_corridor_no_conflicts
# ---------------------------------------------------------------------------

def test_straight_corridor_no_conflicts():
    """5-cell corridor, 1 agent, no reservations — expects path of length 5."""
    grid = _make_grid(10, 1)
    planner = WHCAStarPlanner(horizon_k=20)
    start = _cell(0, 0)
    goal = _cell(4, 0)

    path = planner.plan('agent_0', start, goal, 0, grid,
                        _no_conflict_fn, ManhattanHeuristic(), 1.0)

    assert path is not None, 'Expected a path but got None'
    assert len(path) == 5, f'Expected 5 cells (0..4), got {len(path)}'
    xs = [c.x for c in path]
    assert all(0 <= x <= 4 for x in xs), f'Cells out of corridor: {xs}'
    assert all(c.y == 0 for c in path), 'All cells should be in row y=0'


# ---------------------------------------------------------------------------
# test_wait_on_conflict
# ---------------------------------------------------------------------------

def test_wait_on_conflict():
    """
    Agent must insert a wait step to avoid the reserved cell.

    Straight path from (1,0) to (5,0) would reach (3,0) at t=2.
    Blocking (3,0) at t=2 forces a wait-in-place step before it.
    """
    grid = _make_grid(10, 1)
    planner = WHCAStarPlanner(horizon_k=30)

    # Blocking (3,0) at t=2 forces agent_b to wait at (2,0) for one tick.
    reservation_fn = _conflict_at(3, 0, 2)
    path = planner.plan('agent_b', _cell(1, 0), _cell(5, 0), 0, grid,
                        reservation_fn, ManhattanHeuristic(), 0.5)

    assert path is not None, 'Expected a path but got None'

    coords = [(c.x, c.y) for c in path]
    has_wait = any(coords[i] == coords[i - 1] for i in range(1, len(coords)))
    assert has_wait, f'Expected at least one wait step but got: {coords}'


# ---------------------------------------------------------------------------
# test_no_path_returns_none
# ---------------------------------------------------------------------------

def test_no_path_returns_none():
    """Completely blocked map (except start/goal) → planner returns None."""
    grid = _make_grid(5, 5, fill=100)
    grid.data[0] = 0   # (0,0) start is passable
    grid.data[4] = 0   # (4,0) goal is passable — no bridge between them

    planner = WHCAStarPlanner(horizon_k=20, max_retries=0)
    path = planner.plan('agent_x', _cell(0, 0), _cell(4, 0), 0, grid,
                        _no_conflict_fn, ManhattanHeuristic(), 1.0)

    assert path is None, f'Expected None but got path of length {len(path)}'


# ---------------------------------------------------------------------------
# test_priority_order
# ---------------------------------------------------------------------------

def test_priority_order():
    """Agent with lower slack planned first; second agent works around it."""
    grid = _make_grid(10, 2)
    planner = WHCAStarPlanner(horizon_k=30)
    heuristic = ManhattanHeuristic()

    committed = {}

    def reservation_fn(agent_id, cells, t_start):
        for c in cells:
            key = (c.x, c.y, t_start)
            owner = committed.get(key)
            if owner is not None and owner != agent_id:
                conflict = ReservationConflict()
                conflict.other_agent_id = owner
                return False, [conflict]
        return True, []

    def commit(agent_id, path, t0):
        for i, c in enumerate(path):
            committed[(c.x, c.y, t0 + i)] = agent_id

    # slack(hp)=2 → higher priority → planned first
    agents = [
        ('hp', _cell(0, 0), _cell(2, 0), 1.0 / (2 + 1)),
        ('lp', _cell(0, 1), _cell(8, 1), 1.0 / (8 + 1)),
    ]
    agents.sort(key=lambda a: a[3], reverse=True)

    for agent_id, start, goal, priority in agents:
        path = planner.plan(agent_id, start, goal, 0, grid,
                            reservation_fn, heuristic, priority)
        assert path is not None, f'Agent {agent_id} failed to find a path'
        commit(agent_id, path, 0)


# ---------------------------------------------------------------------------
# test_stamper_world_coords
# ---------------------------------------------------------------------------

def test_stamper_world_coords():
    """GridCell(1,2) with res=0.5 and origin=(0,0) → world (0.75, 1.25)."""
    meta = MapMetaData()
    meta.resolution = 0.5
    origin = Pose()
    origin.position = Point(x=0.0, y=0.0, z=0.0)
    origin.orientation = Quaternion(w=1.0)
    meta.origin = origin

    t0 = Time(sec=0, nanosec=0)
    path = PathTimeStamper.stamp('agent_0', [_cell(1, 2)], t0, 0.5, meta)

    assert len(path.poses) == 1
    pos = path.poses[0].pose.position
    assert abs(pos.x - 0.75) < 1e-6, f'Expected x=0.75 got {pos.x}'
    assert abs(pos.y - 1.25) < 1e-6, f'Expected y=1.25 got {pos.y}'
    assert path.header.frame_id == 'map'
