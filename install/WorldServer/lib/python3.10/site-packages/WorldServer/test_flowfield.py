"""
Standalone test for FlowFieldPlanner.
No ROS2 required. Uses mock GridMap and WorldModel.

Run:  python3 test_flowfield.py
"""

import sys
import math

# ─── Minimal mocks that satisfy the planner's interface ───

class MockCell:
    def __init__(self, cx, cy, occupied=0):
        self.cx = cx
        self.cy = cy
        self.occupied = occupied
    def getOccupied(self):
        return self.occupied
    def __repr__(self):
        return f"Cell({self.cx},{self.cy})"
    def __hash__(self):
        return hash((self.cx, self.cy))
    def __eq__(self, other):
        return self.cx == other.cx and self.cy == other.cy


class MockPose:
    def __init__(self, x, y, theta=0.0):
        self.x = x
        self.y = y
        self.theta = theta


class MockTwist:
    def __init__(self, wx=0.0, wy=0.0, omega=0.0):
        self.wx = wx
        self.wy = wy
        self.omega = omega


class MockAgent:
    def __init__(self, agentId, x, y, state=0, pathVersion=0):
        self._id = agentId
        self._pose = MockPose(x, y)
        self._state = state
        self._pathVersion = pathVersion

    def getAgentId(self):   return self._id
    def getPose(self):      return self._pose
    def getState(self):     return self._state
    def getPathVersion(self): return self._pathVersion


class MockGridMap:
    """
    5x5 grid:
      row 0: F F F F F
      row 1: F B B B F
      row 2: F F F F F
      row 3: F B B B F
      row 4: F F F F F

    F=free(0), B=blocked(100)
    Agent at (0,0), goal at (4,4).
    Only way: go around the walls.
    """
    def __init__(self):
        self.width = 5
        self.height = 5
        self.resolution = 0.5

        raw = [
            [0, 0, 0, 0, 0],
            [0, 100, 100, 100, 0],
            [0, 0, 0, 0, 0],
            [0, 100, 100, 100, 0],
            [0, 0, 0, 0, 0],
        ]

        self.data = []
        for cy in range(self.height):
            row = []
            for cx in range(self.width):
                row.append(MockCell(cx, cy, raw[cy][cx]))
            self.data.append(row)

        self.isCorridor = [[False]*self.width for _ in range(self.height)]
        self.isDoor     = [[False]*self.width for _ in range(self.height)]

        self._mapHash = "testhash_v1"

    def getMapHash(self):
        return self._mapHash

    def isFree(self, cell):
        return cell.occupied == 0

    def inBounds(self, cx, cy):
        return 0 <= cx < self.width and 0 <= cy < self.height

    def neighbors(self, cell, mustFree=False):
        dirs = [(0,-1),(0,1),(1,0),(-1,0)]
        names = ["NORTH","SOUTH","EAST","WEST"]
        result = []
        for (dx,dy), name in zip(dirs, names):
            nx, ny = cell.cx+dx, cell.cy+dy
            if self.inBounds(nx, ny):
                ncell = self.data[ny][nx]
                if mustFree and not self.isFree(ncell):
                    continue
                result.append((ncell, name))
        return result

    def cellToWorld(self, cell):
        wx = (cell.cx + 0.5) * self.resolution
        wy = (cell.cy + 0.5) * self.resolution
        return (wx, wy)

    def worldToCell(self, x, y):
        cx = int(x // self.resolution)
        cy = int(y // self.resolution)
        if self.inBounds(cx, cy):
            return self.data[cy][cx]
        return None


class MockWorldModel:
    def __init__(self, grid):
        self._agents = {}
        self._grid = grid
        self._assignedPaths = {}
        self._pendingAssignPath = []

    def addAgent(self, agent):
        self._agents[agent.getAgentId()] = agent

    def getAgent(self, agentId):
        return self._agents.get(agentId)

    def forEachAgent(self, fn):
        for aid in sorted(self._agents.keys()):
            fn(self._agents[aid])

    def hasActivePath(self, agentId):
        return agentId in self._assignedPaths

    def getPathVersion(self, agentId):
        a = self._agents.get(agentId)
        return a.getPathVersion() if a else None

    def enqueueAssignPath(self, agentId, timedPath, version):
        self._pendingAssignPath.append((agentId, timedPath, version))

    def getMapHash(self):
        return self._grid.getMapHash()


# ─── Tests ───

def test_dijkstra_basic():
    """Verify costToGo is correct on the 5x5 grid."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})

    # Goal at (4,4) — bottom-right
    planner.addGoal(0, 4, 4)
    planner.update(t=0.0)

    # Goal cell itself should have cost 0
    assert planner.getCostToGo(0, 4, 4) == 0.0, "Goal cell cost should be 0"

    # (4,3) is blocked → cost should be INF
    assert planner.getCostToGo(0, 1, 1) == FlowFieldPlanner.INF, \
        "Blocked cell (1,1) should be INF"

    # (0,0) should be reachable
    cost_00 = planner.getCostToGo(0, 0, 0)
    assert cost_00 < FlowFieldPlanner.INF, \
        f"Cell (0,0) should be reachable, got cost={cost_00}"

    # Cost should increase as we move away from goal
    cost_44 = planner.getCostToGo(0, 4, 4)
    cost_34 = planner.getCostToGo(0, 3, 4)
    cost_24 = planner.getCostToGo(0, 2, 4)
    assert cost_44 < cost_34 < cost_24, \
        "Cost should increase away from goal"

    print(f"  costToGo grid:")
    for cy in range(grid.height):
        row_str = "  "
        for cx in range(grid.width):
            c = planner.getCostToGo(0, cx, cy)
            if c >= FlowFieldPlanner.INF:
                row_str += "  ■  "
            else:
                row_str += f"{c:4.1f} "
        print(row_str)

    print("  ✓ Dijkstra basic PASSED")


def test_direction_field():
    """Verify direction pointers lead toward goal."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.update(t=0.0)

    # Goal cell should have no direction (already at goal)
    d = planner.getDirection(0, 4, 4)
    assert d is None, f"Goal cell direction should be None, got {d}"

    # (4,2) should point toward (4,3) or (4,4) — dy should be positive
    d = planner.getDirection(0, 4, 2)
    assert d is not None, "Free reachable cell must have a direction"

    # Follow direction from (0,0) and verify it eventually reaches (4,4)
    cx, cy = 0, 0
    visited = set()
    steps = 0
    while (cx, cy) != (4, 4) and steps < 100:
        d = planner.getDirection(0, cx, cy)
        if d is None:
            break
        visited.add((cx, cy))
        cx += d[0]
        cy += d[1]
        steps += 1
        if (cx, cy) in visited:
            assert False, "Direction field has a cycle!"

    assert (cx, cy) == (4, 4), \
        f"Following directions from (0,0) should reach (4,4), ended at ({cx},{cy})"

    print(f"  Direction trace from (0,0) → (4,4) took {steps} steps")
    print("  ✓ Direction field PASSED")


def test_path_extraction():
    """Verify path is extracted and enqueued correctly."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    # Place agent at (0,0) = world coords (0.25, 0.25)
    agent = MockAgent(agentId=0, x=0.25, y=0.25)
    world.addAgent(agent)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.assignGoalToAgent(agentId=0, goalId=0)
    planner.update(t=1.0)

    # Check that a path was enqueued
    assert len(world._pendingAssignPath) == 1, \
        f"Expected 1 enqueued path, got {len(world._pendingAssignPath)}"

    agentId, timedPath, version = world._pendingAssignPath[0]
    assert agentId == 0
    assert version > 0

    # Check path format
    assert hasattr(timedPath, 'header'), "Path must have header"
    assert hasattr(timedPath.header, 'stamp'), "Header must have stamp"
    assert hasattr(timedPath, 'poses'), "Path must have poses"
    assert len(timedPath.poses) >= 2, "Path must have at least 2 waypoints"

    # Check stamp is comparable to float (WorldModel requirement)
    assert timedPath.header.stamp >= 1.0, "Path start time should be >= current time"

    # Check first pose is near agent position
    first = timedPath.poses[0]
    assert hasattr(first.header, 'stamp'), "PoseStamped must have header.stamp"
    assert hasattr(first.header.stamp, 'sec'), "Stamp must have .sec"
    assert hasattr(first.header.stamp, 'nanosec'), "Stamp must have .nanosec"
    assert hasattr(first.pose, 'position'), "Pose must have position"
    dx = first.pose.position.x - 0.25
    dy = first.pose.position.y - 0.25
    assert math.hypot(dx, dy) < grid.resolution, "First waypoint near agent"

    # Check last pose is near goal
    last = timedPath.poses[-1]
    gx, gy = grid.cellToWorld(grid.data[4][4])
    dx = last.pose.position.x - gx
    dy = last.pose.position.y - gy
    assert math.hypot(dx, dy) < grid.resolution, "Last waypoint near goal"

    # Check timestamps are evenly spaced
    for i in range(len(timedPath.poses) - 1):
        t_i = float(timedPath.poses[i].header.stamp)
        t_j = float(timedPath.poses[i+1].header.stamp)
        dt = t_j - t_i
        assert abs(dt - 0.2) < 0.001, f"dt between waypoints should be 0.2, got {dt}"

    print(f"  Path: {len(timedPath.poses)} waypoints, "
          f"t0={float(timedPath.header.stamp):.1f}, "
          f"version={version}")
    print(f"  First: ({first.pose.position.x:.2f}, {first.pose.position.y:.2f})")
    print(f"  Last:  ({last.pose.position.x:.2f}, {last.pose.position.y:.2f})")
    print("  ✓ Path extraction PASSED")


def test_goal_reached():
    """Verify goal-reached detection."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    # Agent at goal cell center
    gx, gy = grid.cellToWorld(grid.data[4][4])
    agent = MockAgent(agentId=0, x=gx, y=gy)
    world.addAgent(agent)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.assignGoalToAgent(0, 0)

    assert planner.isGoalReached(0), "Agent at goal cell should be reached"

    # Agent far from goal
    agent2 = MockAgent(agentId=1, x=0.25, y=0.25)
    world.addAgent(agent2)
    planner.assignGoalToAgent(1, 0)

    assert not planner.isGoalReached(1), "Agent far from goal should not be reached"

    print("  ✓ Goal reached PASSED")


def test_dirty_flag_no_recompute():
    """Second update with no changes should NOT recompute."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.update(t=0.0)

    # Record the field object identity
    field_before = planner._goalFields[0]

    # Second update — nothing changed
    planner.update(t=0.1)

    field_after = planner._goalFields[0]

    # Should be the SAME object (no recompute)
    assert field_before is field_after, \
        "Field should not recompute when nothing changed"

    print("  ✓ Dirty flag (no recompute) PASSED")


def test_map_change_triggers_recompute():
    """Changing map hash should trigger recompute."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.update(t=0.0)

    field_before = planner._goalFields[0]

    # Simulate map change
    grid._mapHash = "testhash_v2"
    planner.update(t=0.1)

    field_after = planner._goalFields[0]

    assert field_before is not field_after, \
        "Field should recompute when map hash changes"

    print("  ✓ Map change recompute PASSED")


def test_agent_at_goal_no_path():
    """Agent already at goal should NOT get a path assigned."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    gx, gy = grid.cellToWorld(grid.data[4][4])
    agent = MockAgent(agentId=0, x=gx, y=gy)
    world.addAgent(agent)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})
    planner.addGoal(0, 4, 4)
    planner.assignGoalToAgent(0, 0)
    planner.update(t=0.0)

    assert len(world._pendingAssignPath) == 0, \
        "Agent at goal should not receive a path"

    print("  ✓ Agent at goal (no path) PASSED")


def test_multiple_goals():
    """Two goals, two agents, each gets a path to its assigned goal."""
    grid = MockGridMap()
    world = MockWorldModel(grid)

    a0 = MockAgent(agentId=0, x=0.25, y=0.25)  # at (0,0)
    a1 = MockAgent(agentId=1, x=0.25, y=2.25)  # at (0,4)
    world.addAgent(a0)
    world.addAgent(a1)

    from FlowFieldPlanner import FlowFieldPlanner

    planner = FlowFieldPlanner(grid, world, config={"dt_plan": 0.2})

    planner.addGoal(0, 4, 0)  # top-right
    planner.addGoal(1, 4, 4)  # bottom-right

    planner.assignGoalToAgent(0, 0)  # agent 0 → goal 0 (4,0)
    planner.assignGoalToAgent(1, 1)  # agent 1 → goal 1 (4,4)
    planner.update(t=0.0)

    assert len(world._pendingAssignPath) == 2, \
        f"Expected 2 paths, got {len(world._pendingAssignPath)}"

    # Verify each path ends near its goal
    for aid, timedPath, ver in world._pendingAssignPath:
        last = timedPath.poses[-1]
        if aid == 0:
            gx, gy = grid.cellToWorld(grid.data[0][4])
        else:
            gx, gy = grid.cellToWorld(grid.data[4][4])
        dist = math.hypot(last.pose.position.x - gx, last.pose.position.y - gy)
        assert dist < grid.resolution, \
            f"Agent {aid} path should end near its goal, dist={dist:.3f}"

    print("  ✓ Multiple goals PASSED")


# ─── Run all ───

if __name__ == "__main__":
    tests = [
        ("Dijkstra basic",            test_dijkstra_basic),
        ("Direction field",            test_direction_field),
        ("Path extraction",            test_path_extraction),
        ("Goal reached",               test_goal_reached),
        ("Dirty flag (no recompute)",  test_dirty_flag_no_recompute),
        ("Map change recompute",       test_map_change_triggers_recompute),
        ("Agent at goal (no path)",    test_agent_at_goal_no_path),
        ("Multiple goals",             test_multiple_goals),
    ]

    passed = 0
    failed = 0

    for name, fn in tests:
        print(f"\n▶ {name}")
        try:
            fn()
            passed += 1
        except Exception as e:
            print(f"  ✗ FAILED: {e}")
            failed += 1

    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")
    if failed == 0:
        print("All tests passed ✓")
    else:
        sys.exit(1)
