"""
FlowFieldPlanner  –  global navigation via reverse-Dijkstra flow fields.

This is a pure Python class (NOT a ROS2 node). WorldNode instantiates it
and calls  update(world, t)  once per tick, synchronously.

Algorithm summary
─────────────────
For each goal cell, run a reverse Dijkstra (single-source from goal)
across the free-cell graph. This produces:

  costToGo[cy][cx]  = minimum travel cost from (cx,cy) to that goal
  direction[cy][cx]  = (dx,dy) pointing toward the neighbor with lower cost

To get a path for an agent, trace the direction field from the agent's
current cell until the goal cell is reached, then convert to a timed
PlanPath that PathFollower can track.

Fields are cached per goal and only recomputed when the map changes.

Integration
───────────
  WorldNode._onTick():
    ...
    world.beginTick(t)
    flowField.update(world, t)              ← here
    pathFollower.publish_all_for_orca(...)   ← reads paths we just assigned
    integrator.step(t)
    world.commitTick()                      ← pending paths applied here
    ...

Because we use  enqueueAssignPath , paths become visible to PathFollower
on the NEXT tick (after commitTick). This one-tick delay (~0.1 s) is
acceptable and matches standard rolling-horizon planners (RHCR / WHCA*).
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from TimedPath import TimedPath as PlanPath, PoseStamped as PlanPoseStamped


# ─────────────────────────────────────────────────────────
#  Data records
# ─────────────────────────────────────────────────────────

@dataclass
class GoalField:
    """Cached Dijkstra result for one goal cell."""
    goal_cx: int
    goal_cy: int
    cost_to_go: List[List[float]]          # [height][width]
    direction:  List[List[Optional[Tuple[int, int]]]]  # [height][width]
    map_hash:   str                        # hash when this was computed


@dataclass
class AgentPlanRecord:
    """Per-agent planner bookkeeping."""
    goal_id:      int   = -1       # which goal the agent is heading to
    path_version: int   = 0        # monotonic counter, bumped on each assign
    reached_goal: bool  = False    # set when agent arrives


# ─────────────────────────────────────────────────────────
#  Planner
# ─────────────────────────────────────────────────────────

class FlowFieldPlanner:
    """
    Parameters
    ----------
    grid : GridMap
        Read-only access to occupancy, neighbors, cellToWorld, worldToCell.
    config : dict, optional
        "dt_plan"           : float  – seconds between waypoints (default 0.2)
        "speed_fraction"    : float  – fraction of maxSpeed for dt_plan auto-calc (0.7)
        "goal_reach_dist"   : float  – meters to consider goal reached (0.3)
        "congestion_weight" : float  – multiplier for congestion overlay (0.0 = off)
        "congestion_decay"  : float  – per-tick decay factor (0.95)
        "max_path_steps"    : int    – safety cap on path length (5000)
    """

    def __init__(self, grid, config: dict | None = None):
        self._grid = grid
        cfg = config or {}

        # ── Config ──
        self._dt_plan:          float = cfg.get("dt_plan", 0.2)
        self._speed_fraction:   float = cfg.get("speed_fraction", 0.7)
        self._goal_reach_dist:  float = cfg.get("goal_reach_dist", 0.08)
        self._congestion_weight:float = cfg.get("congestion_weight", 0.0)
        self._congestion_decay: float = cfg.get("congestion_decay", 0.95)
        self._max_path_steps:   int   = cfg.get("max_path_steps", 5000)

        # ── Goal registry:  goalId → (cx, cy) ──
        self._goals: Dict[int, Tuple[int, int]] = {}

        # ── Cached fields:  goalId → GoalField ──
        self._fields: Dict[int, GoalField] = {}

        # ── Per-agent state:  agentId → AgentPlanRecord ──
        self._agent_state: Dict[int, AgentPlanRecord] = {}

        # ── Congestion overlay: [height][width] (lazy-init) ──
        self._congestion: Optional[List[List[float]]] = None

        # ── Dirty tracking ──
        self._cached_map_hash: str = ""
        self._dirty_agents: Set[int] = set()     # agents needing new paths

        # ── Logging ──
        self._log = print
        self._logged_init = False

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Goal management
    # ═════════════════════════════════════════════════════

    def setGoals(self, goals: Dict[int, Tuple[int, int]]) -> None:
        """
        Replace entire goal registry.
            goals: { goalId: (cx, cy), ... }
        Invalidates all cached fields.
        """
        self._goals = dict(goals)
        self._fields.clear()   # force recompute for all goals
        # All agents with active goals need new paths
        for aid, rec in self._agent_state.items():
            if rec.goal_id >= 0:
                self._dirty_agents.add(aid)
        self._log(f"[FlowField] Goals set: {self._goals}")

    def addGoal(self, goalId: int, cx: int, cy: int) -> None:
        """Add or update a single goal. Invalidates that goal's field."""
        self._goals[goalId] = (cx, cy)
        self._fields.pop(goalId, None)
        # Mark agents heading to this goal as dirty
        for aid, rec in self._agent_state.items():
            if rec.goal_id == goalId:
                self._dirty_agents.add(aid)

    def removeGoal(self, goalId: int) -> None:
        """Remove a goal. Agents heading there will get no path."""
        self._goals.pop(goalId, None)
        self._fields.pop(goalId, None)
        for aid, rec in self._agent_state.items():
            if rec.goal_id == goalId:
                self._dirty_agents.add(aid)

    def assignGoalToAgent(self, agentId: int, goalId: int) -> None:
        """
        Tell the planner that this agent should navigate to this goal.
        Called by MissionManager or test harness.
        """
        if agentId not in self._agent_state:
            self._agent_state[agentId] = AgentPlanRecord()

        rec = self._agent_state[agentId]
        rec.goal_id = goalId
        rec.reached_goal = False
        self._dirty_agents.add(agentId)

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Per-tick update
    # ═════════════════════════════════════════════════════

    def update(self, world, t: float) -> None:
        """
        Called once per tick by WorldNode, after world.beginTick(t).

        Steps:
          1. Check if map changed → invalidate all cached fields
          2. Ensure flow fields exist for all needed goals
          3. For each dirty agent → extract path, assign to world
          4. Check for goal arrival → clear path
          5. Update congestion overlay (if enabled)
        """
        # ── Step 1: Map change detection ──
        current_hash = self._grid.getMapHash()
        if current_hash != self._cached_map_hash:
            if self._cached_map_hash != "":
                self._log(f"[FlowField] Map changed, invalidating all fields")
            self._cached_map_hash = current_hash
            self._fields.clear()
            # All agents with goals need replanning
            for aid, rec in self._agent_state.items():
                if rec.goal_id >= 0:
                    self._dirty_agents.add(aid)

        # ── Step 2: Ensure fields exist for needed goals ──
        needed_goals = set()
        for aid, rec in self._agent_state.items():
            if rec.goal_id >= 0 and rec.goal_id in self._goals:
                needed_goals.add(rec.goal_id)

        for gid in needed_goals:
            if gid not in self._fields:
                cx, cy = self._goals[gid]
                self._fields[gid] = self._computeField(cx, cy)

        # ── Step 3: Extract paths for dirty agents ──
        for agentId in list(self._dirty_agents):
            self._planForAgent(agentId, world, t)
        self._dirty_agents.clear()

        # ── Step 4: Check goal arrival ──
        self._checkArrivals(world, t)

        # ── Step 5: Congestion overlay ──
        if self._congestion_weight > 0.0:
            self._updateCongestion(world)

        if not self._logged_init:
            self._log(f"[FlowField] Initialized. Goals={len(self._goals)}, "
                      f"Grid={self._grid.width}x{self._grid.height}")
            self._logged_init = True

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Queries
    # ═════════════════════════════════════════════════════

    def getCostToGo(self, goalId: int, cx: int, cy: int) -> float:
        """Cost from cell (cx,cy) to goal. Returns inf if unreachable."""
        f = self._fields.get(goalId)
        if f is None:
            return float("inf")
        return f.cost_to_go[cy][cx]

    def getDirection(self, goalId: int, cx: int, cy: int):
        """Direction pointer at cell toward goal. None if at goal or blocked."""
        f = self._fields.get(goalId)
        if f is None:
            return None
        return f.direction[cy][cx]

    def isGoalReached(self, agentId: int) -> bool:
        """Has this agent arrived at its goal?"""
        rec = self._agent_state.get(agentId)
        return rec.reached_goal if rec else False

    def getAgentGoalId(self, agentId: int) -> int:
        """Which goal is this agent assigned to? -1 if none."""
        rec = self._agent_state.get(agentId)
        return rec.goal_id if rec else -1

    def clearAgent(self, agentId: int) -> None:
        """Remove all planner state for an agent (e.g. agent despawned)."""
        self._agent_state.pop(agentId, None)
        self._dirty_agents.discard(agentId)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Dijkstra
    # ═════════════════════════════════════════════════════

    def _computeField(self, goal_cx: int, goal_cy: int) -> GoalField:
        """
        Reverse Dijkstra from a single goal cell.

        Expands outward from the goal through the free-neighbor graph.
        For each reachable free cell, stores:
          cost_to_go  = minimum cost (meters) to reach the goal
          direction   = (dx, dy) pointing toward the lower-cost neighbor

        Uses grid.neighbors(cell, mustFree=True) for adjacency, which
        returns the same 4-connected free neighbors as grid.freeNeighbors.
        """
        w = self._grid.width
        h = self._grid.height
        res = self._grid.resolution

        INF = float("inf")

        # Initialize grids
        cost = [[INF] * w for _ in range(h)]
        dirn = [[None] * w for _ in range(h)]

        # Validate goal cell
        if not self._grid.inBounds(goal_cx, goal_cy):
            self._log(f"[FlowField] WARNING: goal ({goal_cx},{goal_cy}) out of bounds")
            return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

        goal_cell = self._grid.data[goal_cy][goal_cx]
        if not self._grid.isFree(goal_cell):
            self._log(f"[FlowField] WARNING: goal ({goal_cx},{goal_cy}) is blocked")
            return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

        # Seed goal
        cost[goal_cy][goal_cx] = 0.0
        dirn[goal_cy][goal_cx] = (0, 0)  # at goal: no movement needed

        # Min-heap: (cost, cx, cy)
        # We use (cx, cy) as tiebreaker for determinism
        heap: list = [(0.0, goal_cx, goal_cy)]

        while heap:
            c_u, ux, uy = heapq.heappop(heap)

            # Skip stale entries
            if c_u > cost[uy][ux]:
                continue

            u_cell = self._grid.data[uy][ux]

            # Expand to free neighbors
            # grid.neighbors returns [(Cell, orientationStr), ...]
            for neighbor_cell, _ in self._grid.neighbors(u_cell, mustFree=True):
                vx = neighbor_cell.cx
                vy = neighbor_cell.cy

                # Edge cost: base distance + optional congestion penalty
                edge_cost = res
                if (self._congestion is not None
                        and self._congestion_weight > 0.0):
                    edge_cost += (self._congestion_weight
                                  * self._congestion[vy][vx])

                c_v = c_u + edge_cost

                if c_v < cost[vy][vx]:
                    cost[vy][vx] = c_v
                    # Direction: point FROM neighbor TOWARD current (toward goal)
                    # "If you're at (vx,vy), step toward (ux,uy)"
                    dirn[vy][vx] = (ux - vx, uy - vy)
                    heapq.heappush(heap, (c_v, vx, vy))

        # Count reachable cells for logging
        reachable = sum(1 for row in cost for c in row if c < INF)
        self._log(f"[FlowField] Dijkstra from ({goal_cx},{goal_cy}): "
                  f"{reachable} reachable cells")

        return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Path extraction
    # ═════════════════════════════════════════════════════

    def _planForAgent(self, agentId: int, world, t: float) -> None:
        """
        Extract a path for one agent and enqueue it into WorldModel.

        Steps:
          1. Get agent pose → current cell
          2. Get agent's goal → cached field
          3. Trace direction field from current cell to goal
          4. Convert cell list to timed PlanPath
          5. world.enqueueAssignPath(agentId, path, version)
        """
        rec = self._agent_state.get(agentId)
        if rec is None or rec.goal_id < 0:
            return

        agent = world.getAgent(agentId)
        if agent is None:
            return

        # Goal must exist
        if rec.goal_id not in self._goals:
            self._log(f"[FlowField] Agent {agentId}: goal {rec.goal_id} not registered")
            return

        # Field must be computed
        gfield = self._fields.get(rec.goal_id)
        if gfield is None:
            return

        # Current cell
        pose = agent.getPose()
        current_cell = self._grid.worldToCell(pose.x, pose.y)
        if current_cell is None:
            self._log(f"[FlowField] Agent {agentId}: pose ({pose.x:.2f},{pose.y:.2f}) "
                      f"is out of bounds")
            return

        if not self._grid.isFree(current_cell):
            self._log(f"[FlowField] Agent {agentId}: current cell is blocked")
            return

        # Check reachability
        if gfield.cost_to_go[current_cell.cy][current_cell.cx] == float("inf"):
            self._log(f"[FlowField] Agent {agentId}: goal {rec.goal_id} "
                      f"unreachable from ({current_cell.cx},{current_cell.cy})")
            return

        # ── Trace direction field ──
        cells = self._tracePathCells(
            gfield, current_cell.cx, current_cell.cy,
            gfield.goal_cx, gfield.goal_cy
        )

        if not cells:
            self._log(f"[FlowField] Agent {agentId}: path trace returned empty")
            return

        # ── Convert to timed PlanPath ──
        path = self._cellsToPath(cells, t)

        # ── Assign to WorldModel ──
        rec.path_version += 1
        world.enqueueAssignPath(agentId, path, rec.path_version)

    def _tracePathCells(
        self, gfield: GoalField,
        start_cx: int, start_cy: int,
        goal_cx: int, goal_cy: int
    ) -> List:
        """
        Follow direction pointers from start to goal.

        Returns a list of Cell objects representing the path.
        First element is the start cell, last is the goal cell.
        """
        cells = []
        cx, cy = start_cx, start_cy
        visited = set()

        for _ in range(self._max_path_steps):
            cell = self._grid.data[cy][cx]
            cells.append(cell)

            # Reached goal?
            if cx == goal_cx and cy == goal_cy:
                break

            # Cycle detection
            if (cx, cy) in visited:
                self._log(f"[FlowField] WARNING: cycle at ({cx},{cy})")
                break
            visited.add((cx, cy))

            # Follow direction pointer
            d = gfield.direction[cy][cx]
            if d is None or d == (0, 0):
                # No direction = stuck or at goal
                break

            nx = cx + d[0]
            ny = cy + d[1]

            if not self._grid.inBounds(nx, ny):
                break

            cx, cy = nx, ny
            
        return cells


    def _cellsToPath(self, cells: list, t0: float) -> PlanPath:
        poses = []
        dt = self._dt_plan

        time_cursor = t0

        for i, cell in enumerate(cells):
            wx, wy = self._grid.cellToWorld(cell)

            # ── Dönüş tespiti ──
            is_turn = False
            if 0 < i < len(cells) - 1:
                prev = cells[i - 1]
                nxt  = cells[i + 1]
                # Önceki yön
                dx1 = cell.cx - prev.cx
                dy1 = cell.cy - prev.cy
                # Sonraki yön
                dx2 = nxt.cx - cell.cx
                dy2 = nxt.cy - cell.cy
                # Yön değiştiyse bu bir dönüş
                is_turn = (dx1 != dx2 or dy1 != dy2)

            if is_turn:
                nxt = cells[i + 1]
                nwx, nwy = self._grid.cellToWorld(nxt)

                # Waypoint 1: eski yönle GEL (önceki heading)
                prev = cells[i - 1]
                pwx, pwy = self._grid.cellToWorld(prev)
                yaw_arrive = math.atan2(wy - pwy, wx - pwx)
                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_arrive))
                time_cursor += dt

                # Waypoint 2: AYNI NOKTADA DUR, yeni yöne bak
                yaw_depart = math.atan2(nwy - wy, nwx - wx)
                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_depart))
                time_cursor += dt

                # Waypoint 3: AYNI NOKTADA, hâlâ yeni yöne bakıyor (frenleme zamanı)
                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_depart))
                time_cursor += dt
            else:
                # Düz yol: normal waypoint
                if i < len(cells) - 1:
                    nwx, nwy = self._grid.cellToWorld(cells[i + 1])
                    yaw = math.atan2(nwy - wy, nwx - wx)
                elif i > 0:
                    pwx, pwy = self._grid.cellToWorld(cells[i - 1])
                    yaw = math.atan2(wy - pwy, wx - pwx)
                else:
                    yaw = 0.0

                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw))
                time_cursor += dt

        return PlanPath(t0, poses)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Goal arrival detection
    # ═════════════════════════════════════════════════════

    def _checkArrivals(self, world, t: float) -> None:
        """
        For each agent with an active goal, check if it has arrived.
        If so, clear the path and mark reached_goal = True.

        The MissionManager reads isGoalReached() and decides what happens
        next (start loading timer, assign dropoff, etc.).
        """
        for agentId, rec in self._agent_state.items():
            if rec.goal_id < 0 or rec.reached_goal:
                continue

            agent = world.getAgent(agentId)
            if agent is None:
                continue

            if rec.goal_id not in self._goals:
                continue

            goal_cx, goal_cy = self._goals[rec.goal_id]
            goal_cell = self._grid.data[goal_cy][goal_cx]
            gwx, gwy = self._grid.cellToWorld(goal_cell)

            pose = agent.getPose()
            dist = math.hypot(pose.x - gwx, pose.y - gwy)

            if dist < self._goal_reach_dist:
                rec.reached_goal = True
                world.enqueueClearPath(agentId)
                self._log(f"[FlowField] Agent {agentId} reached goal "
                          f"{rec.goal_id} (dist={dist:.3f}m)")

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Congestion overlay (optional)
    # ═════════════════════════════════════════════════════

    def _updateCongestion(self, world) -> None:
        """
        Track where robots are and make the flow field prefer less-crowded
        routes.  Implements the APF idea from Pertsykovyy et al. 2025.

          1. Decay all cells:  congestion *= decay_factor
          2. For each agent's current cell:  congestion += 1.0
          3. If congestion changed significantly, mark fields as stale

        The congestion values are read by _computeField() as extra edge
        cost, biasing Dijkstra away from crowded cells.
        """
        w = self._grid.width
        h = self._grid.height

        # Lazy init
        if self._congestion is None:
            self._congestion = [[0.0] * w for _ in range(h)]

        # Decay
        decay = self._congestion_decay
        for cy in range(h):
            for cx in range(w):
                self._congestion[cy][cx] *= decay

        # Increment agent cells
        def _mark(agent):
            pose = agent.getPose()
            cell = self._grid.worldToCell(pose.x, pose.y)
            if cell is not None:
                self._congestion[cell.cy][cell.cx] += 1.0

        world.forEachAgent(_mark)

        # Note: we do NOT auto-invalidate fields here because congestion
        # changes gradually. Recomputing every tick would be wasteful.
        # Instead, the caller can set a periodic recompute interval, or
        # we can add a threshold-based invalidation later.