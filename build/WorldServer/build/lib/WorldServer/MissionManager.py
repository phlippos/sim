"""
MissionManager  –  order lifecycle state machine.

Pure Python class (no ROS2 dependency). Called by WorldNode once per tick.

Drives the full order cycle:
    IDLE → PICKUP → LOADING → DELIVERY → UNLOADING → IDLE

Talks to:
    FlowFieldPlanner  – assignGoalToAgent(), isGoalReached()
    WorldModel        – getAgent(), enqueueUpsertAgent() (state transitions)

Does NOT decide WHICH agent gets which order (that's Task Assignment,
future module). It receives orders via  assignOrder(agentId, order)  and
executes them.

Integration in tick loop:
    world.beginTick(t)
    missionManager.update(world, flowField, t)    ← HERE (before flowField)
    flowField.update(world, t)
    pathFollower.publish_all_for_orca(...)
    integrator.step(t)
    world.commitTick()

IMPORTANT: Requires a one-line fix in Agent.__init__():
    self._state = EAgentState.IDLE        # store enum, NOT .value
  Without this, Agent.getState() crashes because int has no .value attr.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple

import math

import numpy as np
from scipy.optimize import linear_sum_assignment

from EAgentStates import EAgentState
from Agent import Agent, Pose, Twist
from FlowFieldPlanner import FlowFieldPlanner
from WarehouseTools import KPIAccumulator
from StationRegistry import StationRegistry
from GridMap import GridMap
# ─────────────────────────────────────────────────────────
#  Order definition
# ─────────────────────────────────────────────────────────

@dataclass
class Order:
    """
    A warehouse order: pick item at one station, deliver to another.

    order_id      : unique identifier
    pickup_goal   : goalId registered in FlowFieldPlanner (the pickup station)
    dropoff_goal  : goalId registered in FlowFieldPlanner (the dropoff station)
    """
    order_id:      int
    pickup_goal:   int
    dropoff_goal:  int


# ─────────────────────────────────────────────────────────
#  Mission leg (per-agent state machine)
# ─────────────────────────────────────────────────────────

class MissionLeg(Enum):
    IDLE       = "IDLE"        # no order assigned
    PICKUP     = "PICKUP"      # navigating to pickup station
    LOADING    = "LOADING"     # at pickup, waiting for cargo load
    DELIVERY   = "DELIVERY"    # navigating to dropoff station
    UNLOADING  = "UNLOADING"   # at dropoff, waiting for cargo unload


@dataclass
class AgentMission:
    """Per-agent mission tracking."""
    agent_id:     int
    order:        Optional[Order]  = None
    leg:          MissionLeg       = MissionLeg.IDLE
    timer:        float            = 0.0     # countdown for loading/unloading
    completed:    int              = 0       # orders completed by this agent


# ─────────────────────────────────────────────────────────
#  MissionManager
# ─────────────────────────────────────────────────────────

class MissionManager:
    """
    Parameters
    ----------
    config : dict, optional
        "loading_time"    : float – seconds to load cargo at pickup (default 2.0)
        "unloading_time"  : float – seconds to unload at dropoff (default 1.0)
    """

    def __init__(self, kpi : KPIAccumulator, stationRegistery : StationRegistry, grid : GridMap , config: dict | None = None):
        self._kpi = kpi
        self._stationReg = stationRegistery
        self._grid = grid
        cfg = config or {}

        self._loading_time:      float = float(cfg.get("loading_time",    2.0))
        self._unloading_time:    float = float(cfg.get("unloading_time",  1.0))
        self._battery_enabled:   bool  = bool(cfg.get("battery_enabled",  False))
        self._assignment_policy: str   = str(cfg.get("assignment",        "fifo"))

        # Per-agent mission state:  agentId → AgentMission
        self._missions: Dict[int, AgentMission] = {}

        # Pending orders not yet assigned to any agent
        self._order_queue: List[Order] = []

        # Completed orders (append-only log)
        self._completed_orders: List[dict] = []

        # Counters
        self._next_order_id: int = 0
        self._dt: float = 0.1  # sim dt, updated from tick
        self._current_t: float = 0.0  # sim time, updated each tick

        self._log = print

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Agent registration
    # ═════════════════════════════════════════════════════

    def registerAgent(self, agentId: int) -> None:
        """
        Register an agent with the mission system.
        Call after spawning the agent in WorldModel.
        """
        if agentId not in self._missions:
            self._missions[agentId] = AgentMission(agent_id=agentId)
            self._log(f"[Mission] Registered agent {agentId}")

    def unregisterAgent(self, agentId: int) -> None:
        """Remove agent from mission tracking."""
        self._missions.pop(agentId, None)

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Order management
    # ═════════════════════════════════════════════════════

    def createOrder(self,t : float, pickup_goal: int, dropoff_goal: int) -> Order:
        """
        Create a new order and add it to the queue.
        Returns the Order for reference.
        """
        order = Order(
            order_id=self._next_order_id,
            pickup_goal=pickup_goal,
            dropoff_goal=dropoff_goal,
        )
        self._next_order_id += 1
        self._order_queue.append(order)
        if self._kpi:
            self._kpi.recordOrderCreated(
                order.order_id,
                t
            )
        self._log(f"[Mission] Order {order.order_id} created: "
                  f"pickup={pickup_goal} → dropoff={dropoff_goal}")
        
        return order

    def assignOrder(self, agentId: int, order: Order) -> bool:
        """
        Directly assign an order to a specific agent.
        Returns False if agent is busy or unregistered.
        """
        mission = self._missions.get(agentId)
        if mission is None:
            self._log(f"[Mission] Agent {agentId} not registered")
            return False

        if mission.leg != MissionLeg.IDLE:
            self._log(f"[Mission] Agent {agentId} busy ({mission.leg.value}), "
                      f"cannot assign order {order.order_id}")
            return False

        mission.order = order
        mission.leg = MissionLeg.PICKUP
        mission.timer = 0.0

        # Remove from queue if it was there
        self._order_queue = [o for o in self._order_queue if o.order_id != order.order_id]

        if self._kpi:
            self._kpi.recordOrderAssigned(order.order_id, self._current_t)
        self._log(f"[Mission] Agent {agentId} assigned order {order.order_id}")
        return True

    # ═════════════════════════════════════════════════════
    #  PUBLIC API  –  Queries
    # ═════════════════════════════════════════════════════

    def getAgentMission(self, agentId: int) -> Optional[AgentMission]:
        return self._missions.get(agentId)

    def getIdleAgents(self) -> List[int]:
        """Return agent IDs that are IDLE and can accept orders."""
        return [aid for aid, m in self._missions.items()
                if m.leg == MissionLeg.IDLE]

    def getPendingOrders(self) -> List[Order]:
        """Orders waiting to be assigned."""
        return list(self._order_queue)

    def getCompletedOrders(self) -> List[dict]:
        return list(self._completed_orders)

    def getTotalCompleted(self) -> int:
        return len(self._completed_orders)

    # ═════════════════════════════════════════════════════
    #  MAIN TICK ENTRY
    # ═════════════════════════════════════════════════════

    def update(self, world, flowField : FlowFieldPlanner, t: float, dt: float) -> None:
        """
        Called once per tick by WorldNode, BEFORE flowField.update().

        For each agent, advance the mission state machine:
          IDLE      + has order  →  set pickup goal, transition to PICKUP
          PICKUP    + reached    →  start loading timer
          LOADING   + timer done →  set dropoff goal, transition to DELIVERY
          DELIVERY  + reached    →  start unloading timer
          UNLOADING + timer done →  mark complete, transition to IDLE

        Also auto-assigns queued orders to idle agents (simple FIFO).
        """
        self._dt = dt
        self._current_t = t

        # ── Auto-assign queued orders to idle agents ──
        self._autoAssignOrders(world)

        # ── Advance each agent's state machine ──
        for agentId in sorted(self._missions.keys()):
            mission = self._missions[agentId]

            if mission.leg == MissionLeg.IDLE:
                # Nothing to do — waiting for order assignment
                continue

            elif mission.leg == MissionLeg.PICKUP:
                self._handlePickup(agentId, mission, world, flowField, t)

            elif mission.leg == MissionLeg.LOADING:
                self._handleLoading(agentId, mission, world, flowField, t)

            elif mission.leg == MissionLeg.DELIVERY:
                self._handleDelivery(agentId, mission, world, flowField, t)

            elif mission.leg == MissionLeg.UNLOADING:
                self._handleUnloading(agentId, mission, world, flowField, t)

    # ═════════════════════════════════════════════════════
    #  STATE HANDLERS
    # ═════════════════════════════════════════════════════

    def _handlePickup(self, agentId, mission : AgentMission, world, flowField : FlowFieldPlanner, t):
        """
        PICKUP state: agent is navigating to the pickup station.

        On first entry: tell FlowFieldPlanner the goal, set agent EXECUTING.
        On subsequent ticks: check if FlowFieldPlanner says goal reached.
        """
        order = mission.order

        # Check if planner already has this goal assigned
        current_goal = flowField.getAgentGoalId(agentId)

        agent = world.getAgent(agentId)
        is_blocked = (agent is not None and
                      agent.getState() == EAgentState.BLOCKED.value)

        if current_goal != order.pickup_goal or is_blocked:
            # First tick in this state, goal was reset, or agent stuck BLOCKED
            if current_goal != order.pickup_goal:
                flowField.assignGoalToAgent(agentId, order.pickup_goal)
            self._setAgentExecuting(agentId, world, t)
            self._log(f"[Mission] Agent {agentId}: PICKUP → "
                      f"navigating to goal {order.pickup_goal}")

        # Check arrival
        if flowField.isGoalReached(agentId):
            mission.leg = MissionLeg.LOADING
            mission.timer = self._loading_time
            self._log(f"[Mission] Agent {agentId}: arrived at pickup, "
                      f"loading for {self._loading_time}s")

    def _handleLoading(self, agentId, mission : AgentMission, world, flowField, t):
        """
        LOADING state: agent is stationary at pickup station, loading cargo.

        Counts down a timer. When done, switches to DELIVERY leg.
        """
        mission.timer -= self._dt

        if mission.timer <= 0.0:
            mission.timer = 0.0
            mission.leg = MissionLeg.DELIVERY
            # Reset planner state so it assigns the new goal
            flowField.assignGoalToAgent(agentId, mission.order.dropoff_goal)
            self._setAgentExecuting(agentId, world, t)
            self._log(f"[Mission] Agent {agentId}: loading done, "
                      f"DELIVERY → goal {mission.order.dropoff_goal}")

    def _handleDelivery(self, agentId, mission : AgentMission, world, flowField : FlowFieldPlanner, t):
        """
        DELIVERY state: agent is navigating to the dropoff station.

        Same pattern as PICKUP but heading to the dropoff goal.
        """
        order = mission.order
        current_goal = flowField.getAgentGoalId(agentId)

        agent = world.getAgent(agentId)
        is_blocked = (agent is not None and
                      agent.getState() == EAgentState.BLOCKED.value)

        if current_goal != order.dropoff_goal or is_blocked:
            if current_goal != order.dropoff_goal:
                flowField.assignGoalToAgent(agentId, order.dropoff_goal)
            self._setAgentExecuting(agentId, world, t)

        if flowField.isGoalReached(agentId):
            mission.leg = MissionLeg.UNLOADING
            mission.timer = self._unloading_time
            self._log(f"[Mission] Agent {agentId}: arrived at dropoff, "
                      f"unloading for {self._unloading_time}s")

    def _handleUnloading(self, agentId, mission : AgentMission, world, flowField : FlowFieldPlanner, t):
        """
        UNLOADING state: agent is stationary at dropoff station.

        When done, order is complete. Agent goes IDLE and is available.
        """
        mission.timer -= self._dt

        if mission.timer <= 0.0:
            mission.timer = 0.0

            # Record completion
            self._completed_orders.append({
                "order_id": mission.order.order_id,
                "agent_id": agentId,
                "completed_at": t,
                "pickup_goal": mission.order.pickup_goal,
                "dropoff_goal": mission.order.dropoff_goal,
            })
            mission.completed += 1
            if self._kpi:
                t_planned = self._kpi._order_assigned_at.get(
                    mission.order.order_id,
                    self._kpi._order_created_at.get(mission.order.order_id, t),
                )
                self._kpi.record_arrival(mission.order.order_id, t, t_planned)
                self._kpi.recordOrderCompleted(
                    mission.order.order_id,
                    agentId,
                    t
                )
            self._log(f"[Mission] Agent {agentId}: order {mission.order.order_id} "
                      f"COMPLETE (total={mission.completed})")

            # Reset mission
            mission.order = None
            mission.leg = MissionLeg.IDLE

            # Set agent IDLE so integrator stops it
            self._setAgentIdle(agentId, world, t)

    # ═════════════════════════════════════════════════════
    #  AUTO-ASSIGN (simple FIFO until Task Assignment exists)
    # ═════════════════════════════════════════════════════

    def _autoAssignOrders(self, world) -> None:
        idle = self.getIdleAgents()
        if not idle or not self._order_queue:
            return

        if self._assignment_policy == "hungarian":
            pairs = self._hungarianAssign(idle, self._order_queue, world)
        else:
            # FIFO: first idle agent gets first queued order
            pairs = list(zip(idle, self._order_queue))

        assigned_order_ids = set()
        for agentId, order in pairs:
            mission = self._missions[agentId]
            mission.order = order
            mission.leg = MissionLeg.PICKUP
            mission.timer = 0.0
            assigned_order_ids.add(order.order_id)
            if self._kpi:
                self._kpi.recordOrderAssigned(order.order_id, self._current_t)
            self._log(f"[Mission] Auto-assigned order {order.order_id} "
                      f"→ agent {agentId}")

        self._order_queue = [
            o for o in self._order_queue if o.order_id not in assigned_order_ids
        ]

    def _hungarianAssign(self, idle: list, orders: list, world) -> list:
        """
        Optimal agent-order matching via linear_sum_assignment.

        Cost = Euclidean distance (grid cells) from agent's current cell to
        the pickup station cell.  When there are more orders than idle agents
        we solve a square |idle| × |idle| sub-problem on the |idle| cheapest
        orders (one per agent).
        """
        n_agents = len(idle)
        n_orders = len(orders)
        res = self._grid.resolution

        def _agent_cell(aid):
            agent = world.getAgent(aid)
            if agent is None:
                return (0, 0)
            pose = agent.getPose()
            cell = self._grid.worldToCell(pose.x, pose.y)
            return (cell.cx, cell.cy) if cell else (0, 0)

        def _pickup_cell(order):
            st = self._stationReg.getStation(order.pickup_goal)
            return (st.cx, st.cy) if st else (0, 0)

        agent_cells  = [_agent_cell(a) for a in idle]
        order_cells  = [_pickup_cell(o) for o in orders]

        # Full cost matrix: n_agents × n_orders
        cost = np.array([
            [math.hypot(ac[0] - oc[0], ac[1] - oc[1]) for oc in order_cells]
            for ac in agent_cells
        ], dtype=float)

        # If more orders than agents, solve on the |n_agents| cheapest orders
        if n_orders > n_agents:
            col_mins = cost.min(axis=0)
            sel_cols = np.argsort(col_mins)[:n_agents]
            work_orders = [orders[c] for c in sel_cols]
            cost = cost[:, sel_cols]
        else:
            work_orders = orders

        row_ind, col_ind = linear_sum_assignment(cost)
        return [(idle[r], work_orders[c]) for r, c in zip(row_ind, col_ind)]

    # ═════════════════════════════════════════════════════
    #  AGENT STATE TRANSITIONS
    # ═════════════════════════════════════════════════════

    def _setAgentExecuting(self, agentId: int, world, t: float) -> None:
        """
        Transition agent to EXECUTING state.

        This is CRITICAL: DynamicsIntegrator zeros out control for IDLE
        agents. Without this transition, agents with paths won't move.

        """
        agent = world.getAgent(agentId)
        if agent is None:
            return

        current = agent.getState()
        target = EAgentState.EXECUTING.value

        if current == target:
            return  # already executing

        try:
            agent.setState(target, now=t)
            world.upsertAgent(agent)
            

        except ValueError as e:
            # FSM transition not allowed (e.g. BLOCKED → EXECUTING is allowed,
            # but if agent is in unexpected state, log and skip)
            self._log(f"[Mission] Agent {agentId}: cannot set EXECUTING: {e}")

    def _setAgentIdle(self, agentId: int, world, t: float) -> None:
        """Transition agent to IDLE. Stops all movement."""
        agent = world.getAgent(agentId)
        if agent is None:
            return

        current = agent.getState()
        target = EAgentState.IDLE.value

        if current == target:
            return

        try:
            agent.setState(target, now=t)
            # Also zero the control so agent stops cleanly
            agent.setControl(Twist(0.0, 0.0, 0.0), now=t)
            world.upsertAgent(agent)
            if self._battery_enabled:
                cell = self._grid.worldToCell(agent.getPose().x, agent.getPose().y)
                nearestCharger = self._stationReg.getNearestChargerWithCapacity(cell.cx, cell.cy)
                dist = math.sqrt((cell.cx - nearestCharger.cx)**2 + (cell.cy - nearestCharger.cy)**2)
                if dist > 0.4:
                    order = self.createOrder(t, nearestCharger.station_id, nearestCharger.station_id)
                    self.assignOrder(agent._agentId, order)
        except ValueError as e:
            self._log(f"[Mission] Agent {agentId}: cannot set IDLE: {e}")

    # ═════════════════════════════════════════════════════
    #  AGENT SPAWNING HELPER
    # ═════════════════════════════════════════════════════

    def spawnAgent(
        self, world, agentId: int,
        cx: int, cy: int, grid,
        maxSpeed: float = 1.5,
        maxAccel: float = 5.0,
        maxTurn:  float = 3.14,
        alphaMax: float = 6.28,
        radius:   float = 0.15,
    ) -> bool:
        """
        Convenience: create an Agent at grid cell (cx,cy) and register it.

        Returns False if cell is invalid.
        """
        if not grid.inBounds(cx, cy):
            self._log(f"[Mission] Cannot spawn agent {agentId}: "
                      f"({cx},{cy}) out of bounds")
            return False

        cell = grid.data[cy][cx]
        if not grid.isFree(cell):
            self._log(f"[Mission] Cannot spawn agent {agentId}: "
                      f"({cx},{cy}) is blocked")
            return False

        wx, wy = grid.cellToWorld(cell)

        agent = Agent(
            agentId=agentId,
            pose=Pose(wx, wy, 0.0),
            twist=Twist(0.0, 0.0, 0.0),
            maxSpeed=maxSpeed,
            maxAccel=maxAccel,
            maxTurn=maxTurn,
            alphaMax=alphaMax,
            radius=radius,
        )

        world.upsertAgent(agent)
        self.registerAgent(agentId)

        self._log(f"[Mission] Spawned agent {agentId} at cell ({cx},{cy}) "
                  f"→ world ({wx:.2f},{wy:.2f})")
        return True

    # ═════════════════════════════════════════════════════
    #  DEBUG
    # ═════════════════════════════════════════════════════

    def __repr__(self):
        legs = {}
        for m in self._missions.values():
            legs[m.leg.value] = legs.get(m.leg.value, 0) + 1
        return (f"MissionManager(agents={len(self._missions)}, "
                f"queued={len(self._order_queue)}, "
                f"completed={len(self._completed_orders)}, "
                f"legs={legs})")
