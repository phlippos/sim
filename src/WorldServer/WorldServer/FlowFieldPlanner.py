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

Fields are cached per goal and recomputed every N frames (default 10)
to reflect current corridor occupancy and congestion.

Integration
───────────
  WorldNode._onTick():
    ...
    world.beginTick(t)
    flowField.update(world, t)              ← here
    pathFollower.computeAllPreferred(...)    ← reads paths we just assigned
    integrator.step(t)
    world.commitTick()                      ← pending paths applied here
    ...
"""

from __future__ import annotations

import heapq
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Deque, List, Optional, Set, Tuple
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
        "dt_plan"                  : float – seconds between waypoints (default 0.2)
        "speed_fraction"           : float – fraction of maxSpeed for dt_plan (0.7)
        "goal_reach_dist"          : float – meters to consider goal reached (0.3)
        "congestion_weight"        : float – multiplier for congestion overlay (8.0)
        "congestion_decay"         : float – per-tick decay factor (0.90)
        "congestion_incr"          : float – per-robot per-tick increment (0.20)
        "max_path_steps"           : int   – safety cap on path length (5000)
        "stationary_threshold"     : int   – frames before replan triggered (45)
        "corridor_arbitration"     : bool  – enable corridor entry queuing (True)
        "field_recompute_interval" : int   – frames between full field recomputes (10)
        "replan_cooldown_frames"   : int   – min frames between replans per agent (10)
        "corridor_grant_window_sec": float – WHCA*: max seconds a direction grant
                                             blocks the approach zone (default inf =
                                             legacy binary behaviour, no expiry)
    """

    def __init__(self, grid, config: dict | None = None):
        self._grid = grid
        cfg = config or {}

        # ── Config ──
        self._dt_plan:               float = cfg.get("dt_plan", 0.2)
        self._speed_fraction:        float = cfg.get("speed_fraction", 0.7)
        self._goal_reach_dist:       float = cfg.get("goal_reach_dist", 0.08)
        # FIX 4: stronger congestion parameters
        self._congestion_weight:     float = cfg.get("congestion_weight", 8.0)
        self._congestion_decay:      float = cfg.get("congestion_decay", 0.90)
        self._congestion_incr:       float = cfg.get("congestion_incr", 0.20)
        self._max_path_steps:        int   = cfg.get("max_path_steps", 5000)
        self._stationary_threshold:  int   = cfg.get("stationary_threshold", 45)
        self._corridor_arbitration:  bool  = cfg.get("corridor_arbitration", True)
        # Reservation: proactively block wrong-direction agents in approach zone
        self._reservation_enabled:   bool  = cfg.get("reservation", False)
        # FIX 3: periodic replan parameters
        self._field_recompute_interval: int = cfg.get("field_recompute_interval", 10)
        self._replan_cooldown_frames:   int = cfg.get("replan_cooldown_frames", 10)
        # Congestion threshold above which rerouting is triggered
        self._congestion_replan_thr: float = cfg.get("congestion_replan_thr", 1.5)
        # Minimum seconds between consecutive replans (legacy cooldown, kept as backup)
        self._replan_cooldown:       float = cfg.get("replan_cooldown", 1.0)
        # FIX 2: corridor capacity (1 = only one robot at a time)
        self._corridor_max_capacity: int = 1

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

        # ── Stationary frame tracking ──
        self._stationary_frames: Dict[int, int] = {}
        self._prev_pos: Dict[int, Tuple[float, float]] = {}
        self._last_replan_t: Dict[int, float] = {}

        # ── FIX 3: frame-based replan tracking ──
        self._frame_counter: int = 0
        self._last_replan_frame: Dict[int, int] = {}
        # Agents waiting in place because no alternative path exists
        self._no_alternative_agents: Set[int] = set()
        # Corridor bottleneck detection: seg_id → list of event timestamps
        self._no_alt_corridor_events: Dict[int, List[float]] = {}

        # ── FIX 2c: Corridor segment data ──
        self._corridor_segment_id: Optional[List[List[int]]] = None
        self._num_corridor_segments: int = 0
        self._segment_orientation: Dict[int, str] = {}
        self._segment_occupants: Dict[int, Set[int]] = {}
        self._segment_direction: Dict[int, Optional[int]] = {}
        self._segment_capacity: Dict[int, int] = {}      # FIX-06: 1-wide→1, 2-wide→2
        self._corridor_queue: Dict[int, Dict[int, Deque]] = {}
        # Agents blocked at corridor entrance (preferred velocity → zero this tick)
        self._waiting_agents: Set[int] = set()
        # FIX 2: starvation detection – frames each agent has been at entrance
        self._entrance_wait_frames: Dict[int, int] = {}
        # Reservation: (cx,cy) → seg_id for cells in the approach zone
        # FIX-06: deepened to 2 hops via BFS (was 1 hop)
        self._approach_cells_seg: Dict[Tuple[int, int], int] = {}
        # FIX-05: junction cells → list of adjacent corridor segment IDs.
        # A junction cell is a free non-corridor cell adjacent to 2+ distinct
        # segments; an agent inside it is treated as occupying ALL those segments.
        self._junction_to_segs: Dict[Tuple[int, int], List[int]] = {}

        # ── WHCA*: time-windowed direction grants ──
        # Simulation time when each segment's direction was last granted.
        # Pass 1.5 (approach-zone blocking) skips agents when the grant is
        # older than corridor_grant_window_sec — prevents indefinite blocking
        # of approach zones even after the corridor has been clear for a while.
        self._segment_grant_start: Dict[int, Optional[float]] = {}
        # float("inf") = disabled (legacy binary behaviour)
        self._corridor_grant_window_sec: float = float(
            cfg.get("corridor_grant_window_sec", float("inf"))
        )

        # ── Logging ──
        self._log = print
        self._logged_init = False

        # ── KPI hook (set via set_kpi after construction) ──
        self._kpi = None

        # ── Pre-recompute trigger snapshot (agent → trigger_cell before last recompute) ──
        self._pre_recompute_triggers: Dict[int, Optional[Tuple[int, int]]] = {}

        self._tryInitCorridorSegments()

    def set_kpi(self, kpi) -> None:
        self._kpi = kpi

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Goal management
    # ═════════════════════════════════════════════════════

    def setGoals(self, goals: Dict[int, Tuple[int, int]]) -> None:
        self._goals = dict(goals)
        self._fields.clear()
        for aid, rec in self._agent_state.items():
            if rec.goal_id >= 0:
                self._dirty_agents.add(aid)
        self._log(f"[FlowField] Goals set: {self._goals}")

    def addGoal(self, goalId: int, cx: int, cy: int) -> None:
        self._goals[goalId] = (cx, cy)
        self._fields.pop(goalId, None)
        for aid, rec in self._agent_state.items():
            if rec.goal_id == goalId:
                self._dirty_agents.add(aid)

    def removeGoal(self, goalId: int) -> None:
        self._goals.pop(goalId, None)
        self._fields.pop(goalId, None)
        for aid, rec in self._agent_state.items():
            if rec.goal_id == goalId:
                self._dirty_agents.add(aid)

    def assignGoalToAgent(self, agentId: int, goalId: int) -> None:
        if agentId not in self._agent_state:
            self._agent_state[agentId] = AgentPlanRecord()
        self._purgeAgentFromQueues(agentId)
        self._no_alternative_agents.discard(agentId)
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

        Integration order (per spec):
          1. Update congestionMap (decay + add robot positions)
          2. Update corridorState: scan who entered / exited
          3. Every 10 frames:
             a. Recompute flow-field costs (corridor occupancy + congestionMap)
             b. Run proactive rerouting for all robots
          4. Ensure fields exist for any newly-needed goals
          5. Stationary tracking
          6. Extract paths for dirty agents
          7. Check goal arrival
          8. Corridor gate arbitration (sets _waiting_agents for WorldNode)
        """
        self._frame_counter += 1

        # Lazy init
        if self._corridor_segment_id is None:
            self._tryInitCorridorSegments()

        # ── Step 1: Congestion overlay ──
        if self._congestion_weight > 0.0:
            self._updateCongestion(world)

        # ── Step 2: Map change detection ──
        current_hash = self._grid.getMapHash()
        if current_hash != self._cached_map_hash:
            if self._cached_map_hash != "":
                self._log(f"[FlowField] Map changed, invalidating all fields")
            self._cached_map_hash = current_hash
            self._fields.clear()
            for aid, rec in self._agent_state.items():
                if rec.goal_id >= 0:
                    self._dirty_agents.add(aid)

        # ── Step 2.5: Scan corridor occupancy (needed BEFORE field recompute) ──
        if self._corridor_segment_id is not None:
            self._scanCorridorOccupancy(world)

        # ── Step 3: Periodic field recompute + proactive rerouting ──
        if self._frame_counter % self._field_recompute_interval == 0:
            # Snapshot triggers on the OLD fields BEFORE recomputing, so
            # _proactiveRerouting can compare old-path trigger vs new-path trigger.
            self._pre_recompute_triggers = self._capturePreRecomputeTriggers(world)
            self._recomputeAllActiveFields()
            if self._corridor_arbitration:
                self._proactiveRerouting(world, t)

        # ── Step 4: Ensure fields exist for needed goals ──
        needed_goals = set()
        for aid, rec in self._agent_state.items():
            if rec.goal_id >= 0 and rec.goal_id in self._goals:
                needed_goals.add(rec.goal_id)
        for gid in needed_goals:
            if gid not in self._fields:
                cx, cy = self._goals[gid]
                self._fields[gid] = self._computeField(cx, cy)

        # ── Step 5: Stationary tracking ──
        self._updateStationaryFrames(world)

        # ── Step 6: Extract paths for dirty agents ──
        for agentId in list(self._dirty_agents):
            self._planForAgent(agentId, world, t)
        self._dirty_agents.clear()

        # ── Step 7: Check goal arrival ──
        self._checkArrivals(world, t)

        # ── Step 8: Corridor gate arbitration ──
        if self._corridor_arbitration and self._corridor_segment_id is not None:
            self._runCorridorGating(world, t)

        if not self._logged_init:
            self._log(
                f"[FlowField] Initialized. Goals={len(self._goals)}, "
                f"Grid={self._grid.width}x{self._grid.height}, "
                f"congestion_weight={self._congestion_weight}, "
                f"segments={self._num_corridor_segments}, "
                f"recompute_interval={self._field_recompute_interval}"
            )
            self._logged_init = True

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Queries
    # ═════════════════════════════════════════════════════

    def getCostToGo(self, goalId: int, cx: int, cy: int) -> float:
        f = self._fields.get(goalId)
        if f is None:
            return float("inf")
        return f.cost_to_go[cy][cx]

    def getDirection(self, goalId: int, cx: int, cy: int):
        f = self._fields.get(goalId)
        if f is None:
            return None
        return f.direction[cy][cx]

    def isGoalReached(self, agentId: int) -> bool:
        rec = self._agent_state.get(agentId)
        return rec.reached_goal if rec else False

    def getAgentGoalId(self, agentId: int) -> int:
        rec = self._agent_state.get(agentId)
        return rec.goal_id if rec else -1

    def clearAgent(self, agentId: int) -> None:
        self._agent_state.pop(agentId, None)
        self._dirty_agents.discard(agentId)
        self._stationary_frames.pop(agentId, None)
        self._prev_pos.pop(agentId, None)
        self._last_replan_t.pop(agentId, None)
        self._last_replan_frame.pop(agentId, None)
        self._waiting_agents.discard(agentId)
        self._no_alternative_agents.discard(agentId)
        self._entrance_wait_frames.pop(agentId, None)
        self._purgeAgentFromQueues(agentId)

    def _purgeAgentFromQueues(self, agentId: int) -> None:
        for seg_queues in self._corridor_queue.values():
            for q in seg_queues.values():
                to_remove = [(t, a) for (t, a) in q if a == agentId]
                for entry in to_remove:
                    q.remove(entry)

    def getBlockedAgents(self) -> Set[int]:
        """
        Return agents that should receive zero preferred velocity this tick.
        Only includes door-gate blocked agents (corridor full / priority wait).
        no_alternative robots are NOT stopped mid-aisle — the door gate handles
        the physical blocking when they reach the entrance.
        """
        return frozenset(self._waiting_agents)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Dijkstra (FIX 1: corridor-aware costs)
    # ═════════════════════════════════════════════════════

    def _computeField(self, goal_cx: int, goal_cy: int) -> GoalField:
        """
        Reverse Dijkstra from a single goal cell.

        FIX 1: corridor cells get additional cost based on current occupancy:
          - occupied (count >= maxCapacity): +999 (virtually blocked)
          - both entrance queues non-empty: +50
          - else: normal congestion penalty

        Non-corridor cells only get congestion penalty if congestion > 1.5
        (threshold prevents low-traffic noise from affecting routing).
        """
        w = self._grid.width
        h = self._grid.height
        res = self._grid.resolution

        INF = float("inf")
        cost = [[INF] * w for _ in range(h)]
        dirn = [[None] * w for _ in range(h)]

        if not self._grid.inBounds(goal_cx, goal_cy):
            self._log(f"[FlowField] WARNING: goal ({goal_cx},{goal_cy}) out of bounds")
            return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

        goal_cell = self._grid.data[goal_cy][goal_cx]
        if not self._grid.isFree(goal_cell):
            self._log(f"[FlowField] WARNING: goal ({goal_cx},{goal_cy}) is blocked")
            return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

        cost[goal_cy][goal_cx] = 0.0
        dirn[goal_cy][goal_cx] = (0, 0)

        heap: list = [(0.0, goal_cx, goal_cy)]

        while heap:
            c_u, ux, uy = heapq.heappop(heap)
            if c_u > cost[uy][ux]:
                continue

            u_cell = self._grid.data[uy][ux]

            for neighbor_cell, _ in self._grid.neighbors(u_cell, mustFree=True):
                vx = neighbor_cell.cx
                vy = neighbor_cell.cy

                edge_cost = res

                # FIX 1: corridor-aware cost overlay
                seg = -1
                if self._corridor_segment_id is not None:
                    seg = self._corridor_segment_id[vy][vx]

                if seg >= 0:
                    occ_count = len(self._segment_occupants.get(seg, set()))
                    qA = self._corridor_queue.get(seg, {}).get(1, deque())
                    qB = self._corridor_queue.get(seg, {}).get(-1, deque())
                    if occ_count >= self._corridor_max_capacity:
                        # Soft penalty: strong enough to force detour when one
                        # exists, but Dijkstra can still route through if needed.
                        edge_cost += 20.0
                    elif qA and qB:
                        # Both queues waiting: mild discouragement (~16 cells)
                        edge_cost += 8.0
                    elif (self._congestion is not None
                          and self._congestion_weight > 0.0):
                        edge_cost += (self._congestion_weight
                                      * self._congestion[vy][vx])
                else:
                    # Non-corridor: original congestion cost (weight=1.0 for S1).
                    # The ORCA/RVO layer handles close-range open-space conflicts.
                    if (self._congestion is not None
                            and self._congestion_weight > 0.0):
                        edge_cost += self._congestion_weight * self._congestion[vy][vx]

                c_v = c_u + edge_cost

                if c_v < cost[vy][vx]:
                    cost[vy][vx] = c_v
                    dirn[vy][vx] = (ux - vx, uy - vy)
                    heapq.heappush(heap, (c_v, vx, vy))

        reachable = sum(1 for row in cost for c in row if c < INF)
        self._log(f"[FlowField] Dijkstra from ({goal_cx},{goal_cy}): "
                  f"{reachable} reachable cells")

        return GoalField(goal_cx, goal_cy, cost, dirn, self._cached_map_hash)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Periodic field recompute (FIX 1)
    # ═════════════════════════════════════════════════════

    def _recomputeAllActiveFields(self) -> None:
        """
        Recompute flow fields for all goals currently in use.
        Runs every field_recompute_interval frames so fields reflect
        current corridor occupancy and congestion. Dijkstra log is suppressed
        during periodic recomputes (too noisy at 10-frame cadence).
        """
        needed = set()
        for rec in self._agent_state.values():
            if rec.goal_id >= 0 and rec.goal_id in self._goals:
                needed.add(rec.goal_id)

        # Silence verbose Dijkstra output during routine recomputes
        real_log = self._log
        self._log = lambda *a, **kw: None
        for gid in needed:
            cx, cy = self._goals[gid]
            self._fields[gid] = self._computeField(cx, cy)
        self._log = real_log

    def _capturePreRecomputeTriggers(self, world) -> "Dict[int, Optional[Tuple[int, int]]]":
        """Snapshot each agent's trigger cell on the CURRENT (pre-recompute) field."""
        result: Dict[int, Optional[Tuple[int, int]]] = {}
        for aid, rec in self._agent_state.items():
            if rec.goal_id < 0 or rec.reached_goal:
                continue
            gfield = self._fields.get(rec.goal_id)
            if gfield is None:
                continue
            agent = world.getAgent(aid)
            if agent is None:
                continue
            pose = agent.getPose()
            cur_cell = self._grid.worldToCell(pose.x, pose.y)
            if cur_cell is None:
                continue
            _, trigger_cell = self._findTriggerOnPath(gfield, cur_cell.cx, cur_cell.cy)
            result[aid] = trigger_cell
        return result

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  FIX 3: Proactive rerouting
    # ═════════════════════════════════════════════════════

    def _proactiveRerouting(self, world, t: float) -> None:
        """
        FIX 3 — runs every field_recompute_interval frames.

        For each robot:
          - Walk its planned path (up to 20 cells ahead)
          - If a congested cell OR busy/occupied corridor is found
            AND it is more than 4 cells away → trigger replan
          - After replan, check if new path still hits the same trigger
            → if yes: no good alternative, robot waits in place
          - Stationary fallback: if stuck > stationary_threshold frames, replan

        No alternative: if the trigger persists after replanning, or if
        the goal is unreachable (cost=inf), add to _no_alternative_agents.
        """
        for agentId, rec in list(self._agent_state.items()):
            if rec.goal_id < 0 or rec.reached_goal:
                self._no_alternative_agents.discard(agentId)
                continue
            if agentId in self._dirty_agents:
                continue

            # Per-agent cooldown
            last_f = self._last_replan_frame.get(agentId, -999)
            if self._frame_counter - last_f < self._replan_cooldown_frames:
                continue

            gfield = self._fields.get(rec.goal_id)
            if gfield is None:
                continue

            agent = world.getAgent(agentId)
            if agent is None:
                continue

            pose = agent.getPose()
            cur_cell = self._grid.worldToCell(pose.x, pose.y)
            if cur_cell is None:
                continue

            # Find trigger: congested/busy cell more than 4 steps ahead
            trigger_step, trigger_cell = self._findTriggerOnPath(
                gfield, cur_cell.cx, cur_cell.cy
            )

            # Stationary fallback
            stationary = self._stationary_frames.get(agentId, 0)
            if trigger_step is None and stationary <= self._stationary_threshold:
                # If the OLD field had a trigger but the new field is clear,
                # the recompute found a congestion detour — record it.
                pre_trigger = self._pre_recompute_triggers.get(agentId)
                if pre_trigger is not None:
                    if self._kpi is not None:
                        self._kpi.recordReplan(agentId, "congestion")
                    self._last_replan_frame[agentId] = self._frame_counter
                    self._dirty_agents.add(agentId)
                if agentId in self._no_alternative_agents:
                    self._no_alternative_agents.discard(agentId)
                continue

            reason = (
                f"congested_cell={trigger_cell} step={trigger_step}"
                if trigger_step is not None
                else f"stationary={stationary}frames"
            )

            # Check if new field (already recomputed) avoids the problem
            new_cost = gfield.cost_to_go[cur_cell.cy][cur_cell.cx]

            if new_cost == float("inf"):
                if agentId not in self._no_alternative_agents:
                    self._log(
                        f"[FlowField][no_alternative] agent={agentId} "
                        f"pos=({cur_cell.cx},{cur_cell.cy}) "
                        f"reason={reason} goal={rec.goal_id} t={t:.2f}"
                    )
                    if self._kpi is not None:
                        self._kpi.recordNoAlternative(agentId)
                self._no_alternative_agents.add(agentId)
                self._stationary_frames[agentId] = 0
                continue

            # Compare NEW-field trigger to the PRE-recompute trigger snapshot.
            # If the recomputed field still routes through the same blocked cell,
            # no detour exists.  Using the pre-recompute snapshot avoids the
            # identity trap of querying the same (new) field twice.
            pre_trigger = self._pre_recompute_triggers.get(agentId)
            if trigger_step is not None and pre_trigger is not None:
                if trigger_cell == pre_trigger:
                    # Field recompute did not find a detour → no alternative
                    if agentId not in self._no_alternative_agents:
                        self._log(
                            f"[FlowField][no_alternative] agent={agentId} "
                            f"no_detour trigger={trigger_cell} t={t:.2f}"
                        )
                        if self._kpi is not None:
                            self._kpi.recordNoAlternative(agentId)
                        # Track for bottleneck detection
                        if trigger_cell is not None:
                            seg = self._corridor_segment_id[trigger_cell[1]][trigger_cell[0]] \
                                  if self._corridor_segment_id else -1
                            if seg >= 0:
                                events = self._no_alt_corridor_events.setdefault(seg, [])
                                events.append(t)
                                # Purge events older than 60s and check rate
                                recent = [e for e in events if t - e < 60.0]
                                self._no_alt_corridor_events[seg] = recent
                                if len(recent) > 5:
                                    self._log(
                                        f"[FlowField][BOTTLENECK] seg={seg} "
                                        f"no_alternative fired {len(recent)}x "
                                        f"in last 60s — topology bottleneck"
                                    )
                    self._no_alternative_agents.add(agentId)
                    self._stationary_frames[agentId] = 0
                    self._last_replan_frame[agentId] = self._frame_counter
                    continue

            # Good detour found → replan
            self._no_alternative_agents.discard(agentId)
            self._stationary_frames[agentId] = 0
            self._last_replan_frame[agentId] = self._frame_counter
            self._last_replan_t[agentId] = t
            self._dirty_agents.add(agentId)

            replan_type = "stationary" if trigger_step is None else "congestion"
            if self._kpi is not None:
                self._kpi.recordReplan(agentId, replan_type)

            self._log(
                f"[FlowField][replan] agent={agentId} reason={reason} "
                f"new_cost={new_cost:.2f} goal={rec.goal_id} t={t:.2f}"
            )

    def _findTriggerOnPath(
        self, gfield: GoalField, start_cx: int, start_cy: int
    ) -> Tuple[Optional[int], Optional[Tuple[int, int]]]:
        """
        Walk up to 20 cells along the flow-field path from (start_cx, start_cy).
        Return (step, (cx, cy)) of the first cell that is a CORRIDOR that:
          - Has an occupant (count >= maxCapacity), OR
          - Has both entrance queues non-empty
        AND is more than 4 steps away.

        Non-corridor cells are intentionally excluded: stations must be visited
        regardless of congestion (robot's goal), and open cells are handled by
        the ORCA/RVO layer. Hard triggers only for capacity-1 corridors.

        Returns (None, None) if no such cell found.
        """
        cx, cy = start_cx, start_cy
        for step in range(20):
            seg = -1
            if self._corridor_segment_id is not None:
                seg = self._corridor_segment_id[cy][cx]

            if seg >= 0:
                occ = len(self._segment_occupants.get(seg, set()))
                qA = self._corridor_queue.get(seg, {}).get(1, deque())
                qB = self._corridor_queue.get(seg, {}).get(-1, deque())
                if occ >= self._corridor_max_capacity or (qA and qB):
                    if step > 4:
                        return (step, (cx, cy))

            d = gfield.direction[cy][cx]
            if d is None or d == (0, 0):
                break
            cx += d[0]
            cy += d[1]
            if not self._grid.inBounds(cx, cy):
                break

        return (None, None)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Path extraction
    # ═════════════════════════════════════════════════════

    def _planForAgent(self, agentId: int, world, t: float) -> None:
        rec = self._agent_state.get(agentId)
        if rec is None or rec.goal_id < 0:
            return

        agent = world.getAgent(agentId)
        if agent is None:
            return

        if rec.goal_id not in self._goals:
            self._log(f"[FlowField] Agent {agentId}: goal {rec.goal_id} not registered")
            return

        gfield = self._fields.get(rec.goal_id)
        if gfield is None:
            return

        pose = agent.getPose()
        current_cell = self._grid.worldToCell(pose.x, pose.y)
        if current_cell is None:
            self._log(f"[FlowField] Agent {agentId}: pose ({pose.x:.2f},{pose.y:.2f}) "
                      f"is out of bounds")
            return

        if not self._grid.isFree(current_cell):
            self._log(f"[FlowField] Agent {agentId}: current cell is blocked")
            return

        if gfield.cost_to_go[current_cell.cy][current_cell.cx] == float("inf"):
            self._log(f"[FlowField] Agent {agentId}: goal {rec.goal_id} "
                      f"unreachable from ({current_cell.cx},{current_cell.cy})")
            return

        cells = self._tracePathCells(
            gfield, current_cell.cx, current_cell.cy,
            gfield.goal_cx, gfield.goal_cy
        )

        if not cells:
            self._log(f"[FlowField] Agent {agentId}: path trace returned empty")
            return

        path = self._cellsToPath(cells, t)

        rec.path_version += 1
        world.enqueueAssignPath(agentId, path, rec.path_version)

    def _tracePathCells(
        self, gfield: GoalField,
        start_cx: int, start_cy: int,
        goal_cx: int, goal_cy: int
    ) -> List:
        cells = []
        cx, cy = start_cx, start_cy
        visited = set()

        for _ in range(self._max_path_steps):
            cell = self._grid.data[cy][cx]
            cells.append(cell)

            if cx == goal_cx and cy == goal_cy:
                break

            if (cx, cy) in visited:
                self._log(f"[FlowField] WARNING: cycle at ({cx},{cy})")
                break
            visited.add((cx, cy))

            d = gfield.direction[cy][cx]
            if d is None or d == (0, 0):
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

            is_turn = False
            if 0 < i < len(cells) - 1:
                prev = cells[i - 1]
                nxt  = cells[i + 1]
                dx1 = cell.cx - prev.cx
                dy1 = cell.cy - prev.cy
                dx2 = nxt.cx - cell.cx
                dy2 = nxt.cy - cell.cy
                is_turn = (dx1 != dx2 or dy1 != dy2)

            if is_turn:
                nxt = cells[i + 1]
                nwx, nwy = self._grid.cellToWorld(nxt)

                prev = cells[i - 1]
                pwx, pwy = self._grid.cellToWorld(prev)
                yaw_arrive = math.atan2(wy - pwy, wx - pwx)
                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_arrive))
                time_cursor += dt

                yaw_depart = math.atan2(nwy - wy, nwx - wx)
                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_depart))
                time_cursor += dt

                poses.append(PlanPoseStamped(time_cursor, wx, wy, yaw_depart))
                time_cursor += dt
            else:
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
                self._no_alternative_agents.discard(agentId)
                self._log(f"[FlowField] Agent {agentId} reached goal "
                          f"{rec.goal_id} (dist={dist:.3f}m)")

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Congestion overlay (FIX 4)
    # ═════════════════════════════════════════════════════

    def _updateCongestion(self, world) -> None:
        """
        FIX 4 — congestion overlay with stronger parameters:
          incr=0.20, decay=0.90, weight=8.0

        Order: increment first, then decay (matches spec).
        Steady-state for 1 continuous robot: 0.20 / (1-0.90) = 2.0
        """
        w = self._grid.width
        h = self._grid.height

        if self._congestion is None:
            self._congestion = [[0.0] * w for _ in range(h)]

        def _mark(agent):
            pose = agent.getPose()
            cell = self._grid.worldToCell(pose.x, pose.y)
            if cell is not None:
                self._congestion[cell.cy][cell.cx] += self._congestion_incr

        world.forEachAgent(_mark)

        decay = self._congestion_decay
        for cy in range(h):
            for cx in range(w):
                v = self._congestion[cy][cx] * decay
                self._congestion[cy][cx] = v if v > 1e-6 else 0.0

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Stationary frame tracking
    # ═════════════════════════════════════════════════════

    def _updateStationaryFrames(self, world) -> None:
        def _update(agent):
            aid = agent.getAgentId()
            pose = agent.getPose()
            prev = self._prev_pos.get(aid)
            if prev is not None:
                dist = math.hypot(pose.x - prev[0], pose.y - prev[1])
                if dist < 0.01:
                    self._stationary_frames[aid] = self._stationary_frames.get(aid, 0) + 1
                else:
                    self._stationary_frames[aid] = 0
            self._prev_pos[aid] = (pose.x, pose.y)

        world.forEachAgent(_update)

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Corridor segment labeling
    # ═════════════════════════════════════════════════════

    def _tryInitCorridorSegments(self) -> None:
        try:
            _ = self._grid.isCorridor
        except AttributeError:
            return

        w = self._grid.width
        h = self._grid.height
        seg_id_map = [[-1] * w for _ in range(h)]
        seg_id = 0

        for cy in range(h):
            for cx in range(w):
                if self._grid.isCorridor[cy][cx] and seg_id_map[cy][cx] == -1:
                    queue = deque([(cx, cy)])
                    seg_id_map[cy][cx] = seg_id
                    seg_cells = [(cx, cy)]
                    while queue:
                        qx, qy = queue.popleft()
                        for nx, ny in [(qx+1, qy), (qx-1, qy), (qx, qy+1), (qx, qy-1)]:
                            if (0 <= nx < w and 0 <= ny < h
                                    and self._grid.isCorridor[ny][nx]
                                    and seg_id_map[ny][nx] == -1):
                                seg_id_map[ny][nx] = seg_id
                                seg_cells.append((nx, ny))
                                queue.append((nx, ny))

                    first_cx, first_cy = seg_cells[0]
                    first_cell = self._grid.data[first_cy][first_cx]
                    fn = self._grid.freeNeighbors.get(first_cell, {})
                    oris = fn.get("orientations", [])
                    if oris and len(oris[0]) == 5:
                        orientation = "V"
                    else:
                        orientation = "H"

                    self._segment_orientation[seg_id] = orientation
                    self._segment_occupants[seg_id] = set()
                    self._segment_direction[seg_id] = None
                    self._segment_grant_start[seg_id] = None
                    self._corridor_queue[seg_id] = {1: deque(), -1: deque()}
                    # FIX-06: capacity = 2 if any cell in segment is 2-wide
                    has2w = (hasattr(self._grid, "isCorridor2Wide")
                             and any(self._grid.isCorridor2Wide[scy][scx]
                                     for (scx, scy) in seg_cells))
                    self._segment_capacity[seg_id] = 2 if has2w else 1
                    seg_id += 1

        self._corridor_segment_id = seg_id_map
        self._num_corridor_segments = seg_id

        # ── FIX-05: detect junction cells ──────────────────────────────────
        # A free non-corridor cell adjacent to 2+ distinct corridor segments
        # acts as a shared bottleneck. Agents inside it are counted as
        # occupants of ALL adjacent segments, so a robot traversing a junction
        # prevents entry from any of the connected corridor arms.
        self._junction_to_segs.clear()
        for jcy in range(h):
            for jcx in range(w):
                if self._grid.isCorridor[jcy][jcx]:
                    continue  # corridor cells are already covered by their segment
                cell = self._grid.data[jcy][jcx]
                fn = self._grid.freeNeighbors.get(cell, {})
                if not fn.get("neighbors"):
                    continue  # wall or isolated cell
                adj: list[int] = []
                for nbr in fn["neighbors"]:
                    s = seg_id_map[nbr.cy][nbr.cx]
                    if s >= 0 and s not in adj:
                        adj.append(s)
                if len(adj) >= 2:
                    self._junction_to_segs[(jcx, jcy)] = adj

        # Precompute approach-zone cells for reservation mode.
        # FIX-06: deepened to 2 hops via BFS from each door cell (was 1 hop).
        # A deeper approach zone lets the system proactively block wrong-direction
        # agents before they waste steps travelling to the corridor mouth.
        self._approach_cells_seg.clear()
        if self._reservation_enabled:
            for acy in range(h):
                for acx in range(w):
                    if not self._grid.isDoor[acy][acx]:
                        continue
                    seg = self._getAdjacentSegment(acx, acy)
                    if seg < 0:
                        continue
                    bfs_q = deque([(acx, acy, 0)])
                    bfs_seen = {(acx, acy)}
                    while bfs_q:
                        qx, qy, depth = bfs_q.popleft()
                        if depth >= 2:
                            continue
                        qcell = self._grid.data[qy][qx]
                        qfn = self._grid.freeNeighbors.get(qcell, {})
                        for nbr in qfn.get("neighbors", []):
                            ncx, ncy = nbr.cx, nbr.cy
                            if (ncx, ncy) in bfs_seen:
                                continue
                            bfs_seen.add((ncx, ncy))
                            if (not self._grid.isCorridor[ncy][ncx]
                                    and not self._grid.isDoor[ncy][ncx]
                                    and (ncx, ncy) not in self._approach_cells_seg):
                                self._approach_cells_seg[(ncx, ncy)] = seg
                            bfs_q.append((ncx, ncy, depth + 1))

    def _getSegmentForCell(self, cx: int, cy: int) -> int:
        if self._corridor_segment_id is None:
            return -1
        if not self._grid.inBounds(cx, cy):
            return -1
        return self._corridor_segment_id[cy][cx]

    def _getAdjacentSegment(self, cx: int, cy: int) -> int:
        cell = self._grid.data[cy][cx]
        fn = self._grid.freeNeighbors.get(cell, {})
        for neighbor in fn.get("neighbors", []):
            seg = self._getSegmentForCell(neighbor.cx, neighbor.cy)
            if seg >= 0:
                return seg
        return -1

    def _intendedDirection(self, agent_cx: int, agent_cy: int,
                           seg_id: int, rec) -> int:
        gfield = self._fields.get(rec.goal_id)
        if gfield is None:
            return 1

        d = gfield.direction[agent_cy][agent_cx]
        if d is None or d == (0, 0):
            return 1

        orientation = self._segment_orientation.get(seg_id, "H")
        if orientation == "H":
            return 1 if d[0] >= 0 else -1
        else:
            return 1 if d[1] >= 0 else -1

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  Corridor occupancy scan (FIX 2: split from gate arbitration)
    # ═════════════════════════════════════════════════════

    def _scanCorridorOccupancy(self, world) -> None:
        """
        Pass 1 of corridor management: scan which robots are in corridor cells.
        Runs before field recompute so fields reflect CURRENT occupancy.
        Also releases segment direction claim when last occupant exits.

        FIX-05: agents in a junction cell (non-corridor cell adjacent to 2+
        distinct segments) are added to the occupant sets of ALL those segments.
        This prevents opposite-direction robots from entering a shared junction
        from different corridor arms simultaneously.
        """
        new_occupants: Dict[int, Set[int]] = {
            sid: set() for sid in range(self._num_corridor_segments)
        }

        def _scan(agent):
            aid = agent.getAgentId()
            pose = agent.getPose()
            cell = self._grid.worldToCell(pose.x, pose.y)
            if cell is None:
                return
            cx, cy = cell.cx, cell.cy
            # Primary: agent inside a corridor segment
            seg = self._getSegmentForCell(cx, cy)
            if seg >= 0:
                new_occupants[seg].add(aid)
            # FIX-05: agent inside a junction cell → occupies ALL adjacent segs
            for adj_seg in self._junction_to_segs.get((cx, cy), []):
                new_occupants[adj_seg].add(aid)

        world.forEachAgent(_scan)

        for seg_id in range(self._num_corridor_segments):
            prev = self._segment_occupants.get(seg_id, set())
            curr = new_occupants[seg_id]
            self._segment_occupants[seg_id] = curr

            # Segment now empty → release direction claim
            # Use `not curr` (not `prev and not curr`) so a stale direction
            # from a granted-but-replanned robot is always cleared when the
            # corridor is empty, preventing permanent deadlock.
            if not curr:
                self._segment_direction[seg_id] = None
                self._segment_grant_start[seg_id] = None

    # ═════════════════════════════════════════════════════
    #  INTERNAL  –  FIX 2: Hard corridor gate
    # ═════════════════════════════════════════════════════

    def _runCorridorGating(self, world, t: float) -> None:
        """
        FIX 2 — hard corridor gate arbitration.

        Capacity = 1: only ONE robot may be inside a segment at a time,
        regardless of travel direction. Any robot at the door while the
        segment is occupied is DENIED entry.

        This is the physical gate that prevents robots from entering a
        full corridor. WorldNode zeros preferred velocity for waiting agents.

        Also enforces: longer-waiting robot from opposite side has priority
        when the segment is empty.

        Debug logging:
          - Every DENY: robot ID, corridor ID, occupants count, queue lengths
          - Starvation: robot waiting > 60 frames at entrance
        """
        self._waiting_agents.clear()

        # No-alternative robots always get zeroed velocity
        self._waiting_agents.update(self._no_alternative_agents)

        if self._corridor_segment_id is None:
            return

        # ── Pass 1.5 (reservation): proactively block wrong-direction agents ──
        # Agents in the approach zone (1 hop outside the door) get zeroed early
        # when the corridor is occupied in the opposite direction.
        # This prevents wasted travel to the doorstep before being turned away.
        if self._reservation_enabled and self._approach_cells_seg:
            def _check_approach(agent):
                aid = agent.getAgentId()
                pose = agent.getPose()
                cell = self._grid.worldToCell(pose.x, pose.y)
                if cell is None:
                    return
                seg = self._approach_cells_seg.get((cell.cx, cell.cy), -1)
                if seg < 0:
                    return
                current_dir = self._segment_direction.get(seg)
                if current_dir is None:
                    return  # corridor direction not established, no early block needed
                # WHCA*: if the grant has expired, open the approach zone
                grant_start = self._segment_grant_start.get(seg)
                if (grant_start is not None
                        and (t - grant_start) > self._corridor_grant_window_sec):
                    return  # grant expired — let approaching agents proceed to the door
                if not self._segment_occupants.get(seg, set()):
                    return  # corridor is empty, let the gate decide
                rec = self._agent_state.get(aid)
                if rec is None or rec.goal_id < 0:
                    return
                dir_sign = self._intendedDirection(cell.cx, cell.cy, seg, rec)
                if dir_sign != current_dir:
                    self._waiting_agents.add(aid)
            world.forEachAgent(_check_approach)

        # ── Pass 2: Find robots at door cells ──
        door_agents: List[Tuple[int, int, int, float]] = []

        def _check_door(agent):
            aid = agent.getAgentId()
            pose = agent.getPose()
            cell = self._grid.worldToCell(pose.x, pose.y)
            if cell is None:
                return
            cx, cy = cell.cx, cell.cy
            if not self._grid.isDoor[cy][cx]:
                return
            seg = self._getAdjacentSegment(cx, cy)
            if seg < 0:
                return
            rec = self._agent_state.get(aid)
            if rec is None or rec.goal_id < 0:
                return
            dir_sign = self._intendedDirection(cx, cy, seg, rec)
            door_agents.append((seg, dir_sign, aid, t))

        world.forEachAgent(_check_door)

        # ── Pass 3: Arbitrate each door agent ──
        for seg_id, dir_sign, aid, arrival_t in door_agents:
            current_dir = self._segment_direction.get(seg_id)
            occupants = self._segment_occupants.get(seg_id, set())

            opposite = -dir_sign
            opp_queue = self._corridor_queue[seg_id].get(opposite, deque())
            same_queue = self._corridor_queue[seg_id].get(dir_sign, deque())

            already_in_opp_queue = any(a == aid for (_, a) in opp_queue)
            already_in_same_queue = any(a == aid for (_, a) in same_queue)

            if already_in_opp_queue or already_in_same_queue:
                if current_dir is None or current_dir == dir_sign:
                    pass  # may enter
                else:
                    self._waiting_agents.add(aid)
                continue

            blocked = False
            capacity = self._segment_capacity.get(seg_id, 1)

            # FIX 2 / FIX-06: block when occupants ≥ segment capacity
            # (1-wide corridors: capacity=1; 2-wide: capacity=2)
            if len(occupants) >= capacity:
                blocked = True
                occ_list = list(occupants)
                qA_len = len(same_queue)
                qB_len = len(opp_queue)
                self._log(
                    f"[FlowField][CORRIDOR_DENY] agent={aid} seg={seg_id} "
                    f"occupants={occ_list} same_q={qA_len} opp_q={qB_len}"
                )
            elif current_dir is not None and current_dir != dir_sign:
                # Corridor direction already claimed this tick (by a same-tick
                # grant to the opposite side) or from a previous-tick grant
                # whose robot hasn't physically entered yet.  Block to prevent
                # two agents entering from opposite ends in the same tick.
                blocked = True
            elif opp_queue:
                # Segment empty but opposite side has been waiting longer
                opp_wait_t = opp_queue[0][0] if opp_queue else t
                same_wait_t = same_queue[0][0] if same_queue else t
                if opp_wait_t < same_wait_t:
                    blocked = True  # opposite side waited longer

            if blocked:
                if not already_in_same_queue:
                    self._corridor_queue[seg_id][dir_sign].append((arrival_t, aid))
                self._waiting_agents.add(aid)

                # Track entrance wait time for starvation detection
                self._entrance_wait_frames[aid] = (
                    self._entrance_wait_frames.get(aid, 0) + 1
                )
                wait_f = self._entrance_wait_frames[aid]
                if wait_f == 60:  # first time crossing threshold
                    self._log(
                        f"[FlowField][STARVATION] agent={aid} seg={seg_id} "
                        f"waiting={wait_f} frames at entrance"
                    )
                elif wait_f > 60 and wait_f % 30 == 0:
                    self._log(
                        f"[FlowField][STARVATION] agent={aid} seg={seg_id} "
                        f"still waiting={wait_f} frames"
                    )
            else:
                # Grant entry
                if current_dir is None:
                    self._segment_direction[seg_id] = dir_sign
                    self._segment_grant_start[seg_id] = t  # WHCA*: record grant time
                self._entrance_wait_frames.pop(aid, None)

        # ── Pass 4: Release queue when corridor is free ──
        for seg_id in range(self._num_corridor_segments):
            occupants = self._segment_occupants[seg_id]
            if occupants:
                continue

            claimed_dir = self._segment_direction[seg_id]
            if claimed_dir is not None:
                continue

            # Segment is free — grant entry to longest-waiting side
            best_dir = None
            best_t = float("inf")
            for dir_sign in [1, -1]:
                q = self._corridor_queue[seg_id].get(dir_sign, deque())
                if q and q[0][0] < best_t:
                    best_t = q[0][0]
                    best_dir = dir_sign

            if best_dir is not None:
                _, grant_aid = self._corridor_queue[seg_id][best_dir].popleft()
                self._segment_direction[seg_id] = best_dir
                self._segment_grant_start[seg_id] = t  # WHCA*: record queue-grant time
                self._waiting_agents.discard(grant_aid)
                self._entrance_wait_frames.pop(grant_aid, None)
                # Trigger replan so the robot gets a fresh path with the
                # corridor now marked free in the flow field
                self._dirty_agents.add(grant_aid)
                self._log(
                    f"[FlowField][CORRIDOR_GRANT] seg={seg_id} "
                    f"agent={grant_aid} dir={best_dir}"
                )
