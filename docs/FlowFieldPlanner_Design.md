# FlowFieldPlanner — Detailed Design Document

## 1. Purpose

The FlowFieldPlanner is the **global navigation** module. Given a set of goal
cells (pick/drop stations) and the grid map, it computes a distance field and
direction field that tells any agent on any free cell which direction to move
to reach the nearest (or assigned) goal. It then extracts per-agent timed
paths and writes them into `WorldModel` so that `PathFollower` can track them.

It is a **pure Python class** (not a ROS2 node). `WorldNode` instantiates it
and calls it synchronously inside the tick loop.

---

## 2. Position in the Tick Loop

```
WorldNode._onTick():
  1. clockPublisher.tickOnce()
  2. world.beginTick(t)
  3. ★ flowField.update(world, t)          ← runs here
  4. pathFollower.publish_all_for_orca(...)  ← reads paths that (3) just wrote
  5. integrator.step(t)
  6. world.commitTick()
  7. publish snapshot
```

Step 3 must come BEFORE step 4 because PathFollower calls
`world.getAssignedPath(agentId)` to load plans. If the flow field wrote new
plans in step 3 via `world.enqueueAssignPath()`, those aren't committed yet —
they're in the pending queue. But `world.commitTick()` in step 6 applies them.

**Problem**: PathFollower reads from `_assignedPaths` (the committed store),
not from the pending queue. So if the flow field enqueues a new path in step 3,
PathFollower won't see it until the NEXT tick (after commit).

**Two solutions**:

- **Option A (simplest)**: Accept one tick delay. The flow field writes,
  commit happens at end of tick, PathFollower sees it next tick. At 10 Hz
  this is 0.1 s — barely noticeable.

- **Option B**: The flow field calls `world.assignPath()` directly (not
  enqueue) during the beginTick phase. This writes to `_assignedPaths`
  immediately, so PathFollower sees it in the same tick. This is safe because
  `beginTick()` already cleared the pending queues, and assignPath only
  touches `_assignedPaths` and the agent's pathVersion — neither of which
  the integrator reads.

**Recommendation**: Option A for now. It's safer, and the one-tick delay
matches how WHCA* and RHCR operate (plan, then execute next cycle).

---

## 3. What It Reads (Inputs)

### 3a. From GridMap (via `self._grid`)

| Field / Method                  | What it provides                           |
|---------------------------------|--------------------------------------------|
| `grid.width`, `grid.height`    | Grid dimensions                            |
| `grid.resolution`              | Cell size in meters                        |
| `grid.data[cy][cx]`            | `Cell` object at column cx, row cy         |
| `grid.isFree(cell)`            | Returns `cell.occupied == EMapMask.FREE.value` (0) |
| `grid.freeNeighbors`           | Dict: `Cell → {"neighbors": [Cell,...], "orientations": [str,...]}` |
| `grid.isCorridor[cy][cx]`      | Bool: exactly 2 free neighbors, collinear  |
| `grid.isDoor[cy][cx]`          | Bool: 1 free neighbor which is a corridor  |
| `grid.cellToWorld(cell)`       | Returns `(xMap, yMap)` — world coords of cell center |
| `grid.worldToCell(x, y)`       | Returns `Cell` or `None`                   |
| `grid.neighbors(cell, mustFree=True)` | Returns `[(Cell, orientationStr), ...]` — 4-connected free neighbors |
| `grid.getMapHash()`            | SHA-256 of occupancy — changes if map mutates |

The **`freeNeighbors`** dict is pre-built by GridMap's BFS during `load()`.
It only contains free cells and their free neighbors. This is the adjacency
graph the flow field traverses. You don't need to call `neighbors()` during
BFS if you iterate `freeNeighbors` directly — it's already filtered.

### 3b. From WorldModel (via `self._world`)

| Method                            | What it provides                        |
|-----------------------------------|-----------------------------------------|
| `world.getAgent(agentId)`        | Returns a **copy** of Agent (or None)   |
| `world.forEachAgent(fn)`         | Iterates agents in sorted ID order      |
| `world.hasActivePath(agentId)`   | Does this agent already have a path?    |
| `world.getPathVersion(agentId)`  | Current path version (int), for bumping |
| `agent.getPose()`                | Returns `Pose(x, y, theta)`             |
| `agent.getState()`               | 0=IDLE, 1=EXECUTING, 2=BLOCKED         |
| `agent.getGoalId()`              | Which goal this agent is targeting (-1=none) |

### 3c. From external (goals)

Goals are the set of cells agents should navigate toward. In your warehouse
scenario, these are pick stations and drop-off stations. Initially you'll
inject them manually. Later, the Task Assignment module will set
`agent.setGoalId(stationId)` and the flow field reads that.

For now, the planner needs a **goal registry**: a dict mapping
`goalId → Cell` (or `goalId → (cx, cy)`). This can be:
- A simple config (list of station coordinates)
- Set dynamically via a method `setGoals(goalDict)`
- Read from agent's goalId field

---

## 4. What It Writes (Outputs)

### 4a. Into WorldModel

```python
world.enqueueAssignPath(agentId, timedPath, version)
```

Where `timedPath` is a **`nav_msgs.msg.Path`** object with:

```
timedPath.header.stamp    → float (sim time when path starts)
timedPath.header.frame_id → "map"
timedPath.poses           → list of PoseStamped
```

Each `PoseStamped` in `timedPath.poses`:

```
pose.header.stamp        → float (sim time for this waypoint)
pose.header.frame_id     → "map"
pose.pose.position.x     → float (world x from cellToWorld)
pose.pose.position.y     → float (world y from cellToWorld)
pose.pose.position.z     → 0.0
pose.pose.orientation     → identity quaternion (or yaw-facing-next)
```

**This is what PathFollower.load_plan() reads.** Specifically it accesses:
- `path.header.stamp` → to get t0
- `path.poses[i].header.stamp` → to infer dt_plan (spacing between waypoints)
- `path.poses[i].pose.position.x / .y` → for spatial tracking

**Version** must be `> agent.getPathVersion()` or the assignment is rejected
by `WorldModel.assignPath()`. The planner tracks a monotonic counter per
agent and increments it each time it assigns a new path.

### 4b. Agent state transitions

When a path is assigned, the agent should transition from IDLE to EXECUTING.
The planner can do:

```python
agent.setState(EAgentState.EXECUTING.value)
world.enqueueUpsertAgent(agent)
```

But be careful: this upsert will also be processed at commitTick, and the
integrator also enqueues upserts. The last-write-wins. Since the planner
runs before the integrator in the tick, the integrator's upsert (which
preserves the state the planner set) will be the final one. This is fine.

When an agent reaches its goal (path exhausted), the planner should:

```python
world.enqueueClearPath(agentId)
# and optionally transition agent to IDLE
```

PathFollower already handles end-of-path gracefully (returns zero control
when `i_best >= N - 1`), so the agent will stop. The planner's job is to
clear the path so the Task Assignment module knows the agent is available.

---

## 5. Data Structures

### 5a. Cost-to-go grid (distance field)

```
_costToGo: list[list[float]]    # [height][width]
```

- `_costToGo[cy][cx]` = minimum cost (in cell-steps or meters) from
  cell (cx, cy) to the nearest goal cell.
- Goal cells have cost = 0.
- Blocked cells have cost = float('inf').
- Unreachable free cells have cost = float('inf').

This is the core output of the reverse-Dijkstra / multi-source BFS.

### 5b. Direction grid (gradient pointers)

```
_direction: list[list[tuple[int,int] | None]]    # [height][width]
```

- `_direction[cy][cx]` = `(dx, dy)` pointing toward the neighbor with
  lower cost. For example `(1, 0)` means "go East" (cx+1).
- Goal cells: `(0, 0)` or `None` (already at goal).
- Blocked cells: `None`.

This is derived from costToGo: for each free cell, pick the neighbor with
the minimum cost and point toward it.

### 5c. Congestion overlay (optional, from Plan.md APF idea)

```
_congestion: list[list[float]]    # [height][width]
```

- Tracks recent robot traffic per cell.
- Each tick: for each agent's current cell, increment by 1.
- Decay: multiply all cells by a factor (e.g., 0.95) each tick.
- When computing costToGo, add `congestionWeight * _congestion[cy][cx]`
  to the cell's traversal cost.
- This biases the flow field away from crowded areas.

Not needed for first implementation. Add later for the experiments.

### 5d. Goal registry

```
_goals: dict[int, Cell]    # goalId → Cell
```

The set of active goal cells. When this changes, the flow field must
recompute (dirty flag).

### 5e. Per-agent planner state

```
_agentPlanState: dict[int, AgentPlanRecord]

AgentPlanRecord:
    goalId: int              # which goal this agent is heading to
    pathVersion: int         # last version assigned (monotonic)
    assignedAtTick: float    # sim time of assignment
    reachedGoal: bool        # true if agent arrived
```

### 5f. Dirty flags

```
_dirtyField: bool       # true if costToGo/direction need full recompute
_dirtyAgents: set[int]  # agent IDs needing new path extraction
```

Set `_dirtyField = True` when:
- Goals change (added/removed)
- Map changes (`grid.getMapHash()` differs from cached hash)
- Congestion overlay significantly changes (optional, periodic)

Set `_dirtyAgents.add(agentId)` when:
- Agent is newly spawned (no path yet)
- Agent finished its path (needs new goal/path)
- Agent's goalId changed (task reassignment)
- Flow field recomputed (all agents need new paths)

---

## 6. Algorithms

### 6a. Multi-source reverse Dijkstra (core)

This is the main computation. It produces `_costToGo` and `_direction`.

**Input**: The set of goal cells (cost = 0) + the grid's free-neighbor graph.

**Algorithm** (identical to your GridMap.BFS but with a priority queue):

```
1. Initialize:
   - _costToGo[cy][cx] = inf for all cells
   - For each goal cell g: _costToGo[g.cy][g.cx] = 0
   - Priority queue Q (min-heap), insert all goals with priority 0

2. While Q not empty:
   - Pop cell u with minimum cost c_u
   - If c_u > _costToGo[u.cy][u.cx]: skip (stale entry)
   - For each free neighbor v of u:
       - cost_v = c_u + edgeCost(u, v)
       - If cost_v < _costToGo[v.cy][v.cx]:
           _costToGo[v.cy][v.cx] = cost_v
           _direction[v.cy][v.cx] = (u.cx - v.cx, u.cy - v.cy)
           Push (cost_v, v) into Q

3. edgeCost(u, v):
   - Base: grid.resolution (physical distance between cell centers)
   - Optional: + congestionWeight * _congestion[v.cy][v.cx]
   - Optional: + corridorPenalty if v is a corridor cell (discourage
     congestion in bottlenecks)
```

**Why Dijkstra instead of BFS**: BFS assumes uniform cost. Once you add
congestion overlay or corridor penalties, costs vary per edge, so you need
Dijkstra. For uniform cost (no overlay), Dijkstra with all-equal weights
degenerates to BFS, so there's no performance loss.

**Neighbor access**: Use `grid.freeNeighbors` dict. It's already built and
only contains free→free edges. Iteration:

```python
for cell, data in grid.freeNeighbors.items():
    for neighbor in data["neighbors"]:
        # cell ↔ neighbor is a free-to-free edge
```

But during Dijkstra you start from goals and expand outward, so you access
neighbors dynamically via `grid.neighbors(cell, mustFree=True)`.

**Complexity**: O(N log N) where N = number of free cells. For a 100×100
grid with ~60% free, that's ~6000 cells, completes in <1 ms.

### 6b. Direction field extraction

After Dijkstra completes, `_direction` is already filled (step 2 above sets
it when updating costToGo). Each cell points toward the neighbor that
brought the shortest-path improvement.

For cells not reached (cost = inf), direction stays None.

### 6c. Path extraction (per agent)

Given an agent at cell S with goal G, trace the direction field from S to G:

```
1. current = grid.worldToCell(agent.pose.x, agent.pose.y)
2. path = [current]
3. While current is not a goal cell and len(path) < maxSteps:
     (dx, dy) = _direction[current.cy][current.cx]
     if (dx, dy) is None: break (unreachable — should not happen)
     next = grid.data[current.cy + dy][current.cx + dx]
     path.append(next)
     current = next
4. If current is not a goal cell: path extraction failed
```

This gives a list of Cells. Convert to `nav_msgs/Path`:

```
For each cell in path at index i:
    wx, wy = grid.cellToWorld(cell)
    t_i = current_t + i * dt_plan

    PoseStamped:
        header.stamp = t_i
        header.frame_id = "map"
        pose.position.x = wx
        pose.position.y = wy
        pose.position.z = 0.0
        pose.orientation = identity (or yaw toward next cell)
```

**`dt_plan`**: the time spacing between waypoints. This controls the planned
speed. If `dt_plan = resolution / agent.maxSpeed`, the agent plans to cross
one cell per time step at max speed. PathFollower uses dt_plan to derive
`v_plan` (segment distance / dt_plan), which becomes the feedforward speed.

A sensible default: `dt_plan = grid.resolution / (0.7 * agent.maxSpeed)`.
The 0.7 factor leaves headroom for acceleration/deceleration.

**maxSteps**: safety bound to prevent infinite loops if the direction field
has a cycle (shouldn't happen with correct Dijkstra, but defensive).
Set to `width * height` as absolute max.

### 6d. Incremental updates (D*-Lite style — future)

For the first implementation, do a full recompute whenever `_dirtyField` is
set. This is fine for maps up to ~200×200 at 10 Hz (recompute takes <10 ms).

For later (your Plan.md mentions D*-Lite):

When a cell changes cost (obstacle added/removed):
1. Mark affected cells
2. Propagate cost changes outward using a priority queue
3. Only update cells whose cost actually changes

This avoids recomputing the entire field for local changes. Implement this
as an optimization after the basic version works.

---

## 7. Public API

```python
class FlowFieldPlanner:

    def __init__(self, grid: GridMap, world: WorldModel, config: dict):
        """
        grid:   GridMap instance (read-only access to occupancy, neighbors)
        world:  WorldModel instance (read agents, write paths)
        config: {
            "dt_plan": 0.2,              # seconds between waypoints
            "congestion_weight": 0.0,    # 0 = disabled
            "congestion_decay": 0.95,    # per-tick decay factor
            "corridor_penalty": 0.0,     # extra cost for corridor cells
            "recompute_every_n": 10,     # force recompute every N ticks (0=only when dirty)
        }
        """

    def setGoals(self, goals: dict[int, tuple[int, int]]):
        """
        Set or replace the goal registry.
        goals: {goalId: (cx, cy), ...}
        Marks field as dirty.
        """

    def addGoal(self, goalId: int, cx: int, cy: int):
        """Add a single goal. Marks field as dirty."""

    def removeGoal(self, goalId: int):
        """Remove a goal. Marks field as dirty."""

    def assignGoalToAgent(self, agentId: int, goalId: int):
        """
        Tell the planner that this agent should navigate to this goal.
        Marks agent as needing a new path.
        Called by Task Assignment module (or manually for testing).
        """

    def update(self, t: float):
        """
        Called once per tick by WorldNode.
        1. Check dirty flags
        2. If field dirty: recompute Dijkstra
        3. For each dirty agent: extract path, assign to WorldModel
        4. Check for agents that reached their goals: clear path, mark IDLE
        5. Update congestion overlay (if enabled)
        """

    # ── Queries (for debugging / metrics) ──

    def getCostToGo(self, cx: int, cy: int) -> float:
        """Cost from cell to nearest goal. inf if unreachable."""

    def getDirection(self, cx: int, cy: int) -> tuple[int,int] | None:
        """Direction pointer at cell. None if goal or blocked."""

    def getFieldAsFlat(self) -> list[float]:
        """Flat list of costToGo values (row-major) for visualization."""

    def isGoalReached(self, agentId: int) -> bool:
        """Has this agent's cell reached the goal cell?"""
```

---

## 8. Internal Methods

```python
def _recomputeField(self):
    """Full multi-source Dijkstra from all goals. Sets _costToGo, _direction."""

def _extractPath(self, agentId: int, t: float) -> nav_msgs.msg.Path | None:
    """Trace direction field from agent's cell to goal. Returns timed Path or None."""

def _cellsToTimedPath(self, cells: list[Cell], t0: float) -> nav_msgs.msg.Path:
    """Convert cell list to nav_msgs/Path with timed PoseStamped entries."""

def _checkGoalReached(self, agentId: int) -> bool:
    """Is agent's current cell the same as (or adjacent to) its goal cell?"""

def _updateCongestion(self):
    """Decay all cells, then increment cells occupied by agents."""

def _checkMapChanged(self) -> bool:
    """Compare grid.getMapHash() to cached. If different, mark dirty."""

def _nextPathVersion(self, agentId: int) -> int:
    """Return and increment the monotonic version counter for this agent."""
```

---

## 9. Lifecycle in WorldNode

### 9a. Construction (in `WorldNode.__init__`)

```python
self._flowField = FlowFieldPlanner(
    grid=self._grid,
    world=self._world,
    config={
        "dt_plan": 0.2,
        "congestion_weight": 0.0,
        "corridor_penalty": 0.0,
    }
)

# Register goal stations (coordinates of pick/drop stations in your map)
self._flowField.setGoals({
    0: (8, 3),   # station 0 at grid column 8, row 3
    1: (8, 6),   # station 1 at grid column 8, row 6
})
```

### 9b. Per-tick call (in `WorldNode._onTick`)

```python
self._flowField.update(current_t)
```

### 9c. Agent lifecycle integration

When an agent is spawned and assigned a task:
```python
flowField.assignGoalToAgent(agentId=0, goalId=0)
```

When the planner detects the agent reached the goal, it:
1. Calls `world.enqueueClearPath(agentId)`
2. Sets agent state to IDLE
3. Marks `_agentPlanState[agentId].reachedGoal = True`
4. The Task Assignment module (future) queries this and assigns a new task

---

## 10. How PathFollower Consumes the Output

PathFollower.load_plan() reads from `world.getAssignedPath(agentId)`:

```python
ap = world.getAssignedPath(agentId)
# ap = {"timedPath": nav_msgs.msg.Path, "version": int}

path = ap["timedPath"]
path.header.stamp       → t0 (plan start time)
path.poses              → list of PoseStamped
path.poses[i].header.stamp → t_i (time for waypoint i)
path.poses[i].pose.position.x → world x
path.poses[i].pose.position.y → world y
```

PathFollower then:
1. Infers `dt_plan` from the spacing between consecutive pose stamps
2. Computes which waypoint the agent should be at now (time-based index)
3. Finds the spatially closest waypoint in a slack window
4. Selects a lookahead point ahead of that
5. Computes velocity command toward the lookahead point

**Critical detail**: PathFollower uses **world coordinates** (from
`cellToWorld`), not cell indices. The planner must convert each cell in the
traced path to world coordinates using `grid.cellToWorld(cell)`.

**The pose timestamps must be evenly spaced.** PathFollower computes
`dt_plan` as the median of consecutive stamp differences. If they're uneven,
the speed profile will be erratic. Use constant `dt_plan` spacing.

---

## 11. Goal Reached Detection

The planner needs to know when an agent has arrived at its goal so it can
clear the path and free the agent for the next task.

**Method**: Each tick, for each agent with an active path, check if the
agent's current cell is the goal cell (or within one cell of it):

```python
agent = world.getAgent(agentId)
pose = agent.getPose()
currentCell = grid.worldToCell(pose.x, pose.y)
goalCell = _goals[planState.goalId]

reached = (currentCell.cx == goalCell.cx and currentCell.cy == goalCell.cy)
```

Also check if PathFollower has exhausted the path: if `agent.getState()`
is IDLE (PathFollower returns zero control at end of path), the agent has
effectively stopped. But the planner shouldn't rely on this — it should
do its own spatial check.

**Tolerance**: An agent may stop slightly before the exact cell center due
to dynamics. Use a distance threshold:

```python
wx, wy = grid.cellToWorld(goalCell)
dist = math.hypot(pose.x - wx, pose.y - wy)
reached = dist < grid.resolution * 0.5
```

---

## 12. Multi-goal vs. Single-goal Modes

### Multi-goal (default)

All goal cells are sources in the Dijkstra. The direction field points each
cell toward the NEAREST goal. This is what your Plan.md describes:

> "all goals (stations) are sources, so each robot just follows the gradient
>  to the nearest open station"

Good for the case where any station will do (e.g., nearest drop-off).

### Per-agent goal (assigned)

If each agent has a specific assigned goal (from Task Assignment), you need
separate flow fields per goal — or a single field won't route agent A to
goal 2 when goal 1 is closer.

**Solutions**:

- **Mask goals per agent**: For each agent, run path extraction but only
  stop at the agent's assigned goal, not the nearest. The direction field
  still points to nearest, but during path extraction you keep following
  until you hit the assigned goal. **This doesn't work** — the gradient
  leads to the nearest goal, not the assigned one.

- **Per-goal flow fields**: Compute a separate distance field for each goal.
  `_costToGoPerGoal[goalId][cy][cx]`. Agent extracts path from its goal's
  field. Memory: `numGoals × H × W` floats. For 5 stations on a 100×100
  grid, that's 5 × 10K = 50K floats = 400 KB. Fine.

- **Single field with goal masking**: When computing the field for agent A's
  goal, only seed that one goal. Recompute per unique goal assignment.
  Cache the result: if 10 agents share goal 0, compute goal 0's field once.

**Recommendation**: Start with per-goal flow fields, cached by goalId. When
Task Assignment tells the planner "agent 3 → goal 1", the planner checks if
goal 1's field is already computed. If so, reuse it. If not, run Dijkstra
from just goal 1 and cache it.

This is efficient because:
- Number of distinct goals is small (2–10 stations typically)
- Each field recomputes only when the map changes
- Path extraction per agent is O(path_length), trivial

---

## 13. Edge Cases

### Agent on a blocked cell
The integrator should prevent this, but defensively: if
`grid.worldToCell(pose)` returns a blocked cell, log a warning and don't
extract a path. The agent is stuck — the integrator's rejection system
will handle it.

### Agent already has an active path (same goal)
Don't re-assign if the existing path is still valid. Check:
`world.hasActivePath(agentId) and planState.goalId == newGoalId`.
Skip path extraction. Only re-extract if:
- Goal changed
- Map changed (field recomputed, old path may be invalid)
- Agent deviated significantly from the path (optional)

### Unreachable goal
If `_costToGo[goalCell.cy][goalCell.cx]` is inf for a goal (shouldn't happen
if the goal is a free cell), or if an agent's cell has inf cost (isolated
area), path extraction will fail. Return None and log a warning. The agent
stays IDLE.

### No goals registered
`_costToGo` stays all-inf. No paths assigned. Agents idle. This is valid
during startup before the Task Assignment module activates.

### Path crosses a newly blocked cell
If the map changes mid-run (obstacle appears), the planner's dirty flag
triggers a field recompute. All active paths become stale. The planner
should re-extract paths for all agents whose cached path is invalid.
Simplest approach: when field recomputes, add all agents with active paths
to `_dirtyAgents`.

---

## 14. Performance Budget

Your tick is 100 ms (10 Hz). The flow field should consume well under 10 ms
to leave room for PathFollower, ORCA, integrator, and publishers.

| Operation                    | Cost             | Frequency          |
|------------------------------|------------------|--------------------|
| Full Dijkstra (100×100 grid) | ~1–3 ms          | When goals/map change |
| Path extraction (one agent)  | ~0.01 ms         | Per dirty agent    |
| Congestion update            | ~0.1 ms          | Every tick         |
| Dirty check                  | ~0.001 ms        | Every tick         |

For 50 agents with paths averaging 30 cells: extraction total ~0.5 ms.
For 5 goal fields cached: worst case 5 × 3 ms = 15 ms on map change, but
this is rare (once at startup, then only on dynamic obstacles).

**Conclusion**: Well within budget. No optimization needed initially.

---

## 15. Testing Plan

### Unit tests (standalone, no ROS2)

1. **Trivial grid**: 3×3, one obstacle, one goal. Verify costToGo and
   direction are correct by hand.

2. **Unreachable cell**: Agent in an isolated region. Verify path extraction
   returns None.

3. **Multiple goals**: Two goals on a 5×5 grid. Verify each cell points to
   the nearest goal.

4. **Path extraction**: Place agent at (0,0), goal at (4,4). Extract path.
   Verify it's a valid sequence of adjacent cells ending at (4,4).

5. **Timed path format**: Verify the output nav_msgs/Path has correct
   header.stamp, evenly spaced pose stamps, and world coordinates matching
   cellToWorld.

6. **Dirty flag**: Change a goal, verify field recomputes. Don't change
   anything, verify field is not recomputed.

7. **Version monotonicity**: Assign path twice. Verify second version >
   first.

### Integration test (with WorldNode)

1. Spawn an agent at a free cell. Set a goal. Run 50 ticks. Verify the
   agent moved toward the goal (check pose in snapshot).

2. Let agent reach goal. Verify path is cleared and agent stops.

3. Change the goal mid-run. Verify agent changes direction.

---

## 16. Future Extensions (from Plan.md)

| Feature                      | Where it hooks in                            |
|------------------------------|----------------------------------------------|
| Congestion overlay (APF)     | `_updateCongestion()` + `edgeCost()` modifier |
| D*-Lite incremental          | Replace `_recomputeField()` with incremental  |
| Corridor cost penalty        | `edgeCost()` checks `grid.isCorridor`         |
| Dynamic obstacle handling    | `_checkMapChanged()` triggers recompute       |
| Heatmap visualization        | `getFieldAsFlat()` → publish as custom msg → Unity overlay |
| Optimality gap metric        | Compare `_costToGo` path length to per-agent A* |
