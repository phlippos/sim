import sys, os
sys.path.append(os.path.dirname(__file__))
import copy
from collections import OrderedDict
from dataclasses import dataclass
from typing import Tuple
import hashlib
import struct

from AgentSnapshot import *
from TickSnapshot import *
from GridMap import *
from Agent import *
from EAgentStates import *

class WorldModel:
    """
    `WorldModel` is the authoritative, in-memory state used inside `world_node`.
    Deterministic, fast, and predictable; all per-tick reads/writes happen here.
    """
    def __init__(self,gridmap):
        self._agents = dict()                # agent_id -> Agent
        self._ordersInFlight = list()
        self._grid = gridmap
        self._assignedPaths = dict()         # agent_id -> {"timedPath": T, "version": int}
        self._current_t = 0.0
        self._pendingAssignPath = []         # list[(agent_id, timedPath, version)]
        self._pendingStateUpdate = []        # list[(Agent,)]
        self._pendingClearPath = []          # list[(agent_id)]
        self._rejectedJobs = []              # list of dict records (append-only)
        self._snapshot = None                # TickSnapshot or None
    #----------- Init ----------
    def init(self):
        self._grid.load()
    # ---------- Queries ----------
    def getAgent(self, agentId):
        a = self._agents.get(agentId, None)
        return copy.copy(a) if a is not None else None

    def forEachAgent(self, f):
        for agent_id in sorted(self._agents.keys()):
            f(self._agents[agent_id])

    def countAgents(self):
        return len(self._agents)

    def getAssignedPath(self, agentId):
        ap = self._assignedPaths.get(agentId, None)
        return copy.copy(ap) if ap is not None else None
    
    def getCurrentPath(self, agentId):
        if self.hasActivePath(agentId):
            return self._assignedPaths[agentId]
        return None

    def hasActivePath(self, agentId):
        return agentId in self._assignedPaths.keys()

    def getPathVersion(self, agentId):
        agent = self._agents.get(agentId, None)
        if agent is None:
            return None
        get_v = getattr(agent, "getPathVersion", None)
        return agent.getPathVersion() if callable(get_v) else None

    def getSnapshot(self):
        return self._snapshot

    # ---------- Mutations (applied at commit) ----------
    def upsertAgent(self, newAgentState):
        agent_id = newAgentState.getAgentId()

        # Pose-on-free invariant — validate BEFORE registering so a new agent
        # is never left in self._agents with an invalid (blocked) pose.
        pose = newAgentState.getPose()
        cell = self._grid.worldToCell(pose.x, pose.y)
        if cell is None:
            raise ValueError(f"[WORLDMODEL] cell cannot empty. ")

        if not self._grid.inBounds(cell.cx, cell.cy):
            self._rejectedJobs.append({
                "op": "upsertAgent",
                "agent_id": agent_id,
                "tick": self._current_t,
                "state": newAgentState,
                "error": "out_of_bounds"
            })
            return False

        if not self._grid.isFree(cell):
            self._rejectedJobs.append({
                "op": "upsertAgent",
                "agent_id": agent_id,
                "tick": self._current_t,
                "state": newAgentState,
                "cell": cell,
                "error": "blocked_cell"
            })
            return False

        # Validation passed — register on first insert, then commit update
        if agent_id not in self._agents:
            self._agents[agent_id] = newAgentState
        agent = self._agents[agent_id]
        agent.setPose(newAgentState.getPose(), self._current_t)
        agent.setTwist(newAgentState.getTwist(), self._current_t)
        agent.setControl(newAgentState.getControl(), self._current_t)
        agent.setState(newAgentState.getState(), self._current_t)
        return True

    def assignPath(self, agentId, timedPath, v):
        # Agent must exist
        agent = self._agents.get(agentId, None)
        if agent is None:
            self._rejectedJobs.append({
                "op": "assignPath",
                "agent_id": agentId,
                "tick": self._current_t,
                "timedPath": timedPath,
                "error": "unknown_agent"
            })
            return False

        # Time must be monotonic (no plans starting in the past)
        if timedPath.header.stamp < self._current_t:
            self._rejectedJobs.append({
                "op": "assignPath",
                "agent_id": agentId,
                "tick": self._current_t,
                "timedPath": timedPath,
                "error": "t0_in_past"
            })
            return False

        # Version must be strictly increasing
        current_v = getattr(agent, "getPathVersion", None)
        current_version = agent.getPathVersion() if callable(current_v) else None
        if current_version is not None and not (v > current_version):
            self._rejectedJobs.append({
                "op": "assignPath",
                "agent_id": agentId,
                "tick": self._current_t,
                "version": v,
                "path_version": current_version,
                "error": "stale_plan_version"
            })
            return False

        # Accept plan
        self._assignedPaths[agentId] = {"timedPath": timedPath, "version": v}

        # If agent tracks version, bump it now to keep future checks consistent
        set_v = getattr(agent, "setPathVersion", None)
        if callable(set_v):
            agent.setPathVersion(v)

        return True

    def clearPath(self, agentId):
        return self._assignedPaths.pop(agentId, None)

    def setAgentControl(self, agentId, control, t=None):
        """Write desired control directly to the live agent (no queue, no validation)."""
        agent = self._agents.get(agentId)
        if agent is not None:
            agent.setControl(control, now=t if t is not None else self._current_t)
    # ---------- Queues ----------
    def enqueueAssignPath(self, agentId, timedPath, v):
        self._pendingAssignPath.append((agentId, timedPath, v))

    def enqueueUpsertAgent(self, newAgentState):
        self._pendingStateUpdate.append((newAgentState,))
    
    def enqueueClearPath(self, agentId):
        self._pendingClearPath.append((agentId,))

    # ---------- Tick lifecycle ----------
    def beginTick(self, t):
        # Read phase
        self._current_t = t
        self._pendingAssignPath.clear()
        self._pendingStateUpdate.clear()
        self._pendingClearPath.clear()

    def commitTick(self):
        # Write phas
        self.applyfuncs([self.upsertAgent] * len(self._pendingStateUpdate),
                        self._pendingStateUpdate)
        self.applyfuncs([self.clearPath] * len(self._pendingClearPath),
                        self._pendingClearPath)
        self.applyfuncs([self.assignPath] * len(self._pendingAssignPath),
                        self._pendingAssignPath)

        #  deterministic snapsho
        agent_ids = sorted(self._agents.keys())
        agent_snaps = tuple(
            AgentSnapshot(
                agent_id,
                *self._agents[agent_id].getPose(),
                *self._agents[agent_id].getTwist(),
                self._agents[agent_id].getState(),
                self.hasActivePath(agent_id),
                self._agents[agent_id].getPathVersion(),
                self._agents[agent_id].getRadius()
            )
            for agent_id in agent_ids
        )

        self._snapshot = TickSnapshot(
            tick=self._current_t,
            mapHash=self._grid.getMapHash(),
            mapVersion=self._grid.getMapVersion(),
            agents=agent_snaps
        )

    @staticmethod
    def applyfuncs(funcs, paramlist):
        for func, params in zip(funcs, paramlist):
            func(*params)
    # ----------------- tests -----------------
    def mapLoadHashtest(self):
        print(f"maphash : {self._grid.getMapHash()} \nmapVersion : {self.getMapVersion()}")


