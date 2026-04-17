"""
CollisionAvoidanceBase  —  abstract interface for all avoidance policies.

Every policy receives preferred velocities (from PathFollower) and writes
safe velocities (to agent.setControl). The only difference is HOW the
safe velocity is computed.

Tick loop:
    preferred = pathFollower.computeAllPreferred(world, t, dt)
    avoidance.step(world, preferred, t, dt)   ← polymorphic call
    integrator.step(t)
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

from Agent import Twist


# ─────────────────────────────────────────────────────────
#  Shared data types
# ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class AgentState2D:
    """Lightweight snapshot of one agent for avoidance computation."""
    agent_id: int
    px: float          # position x
    py: float          # position y
    vx: float          # current velocity x
    vy: float          # current velocity y
    radius: float      # collision radius
    max_speed: float   # speed cap


@dataclass(frozen=True)
class HalfPlane:
    """
    A half-plane constraint in 2D velocity space.
    All velocities v satisfying  dot(normal, v - point) >= 0  are ALLOWED.
    """
    px: float    # point on the boundary (x)
    py: float    # point on the boundary (y)
    nx: float    # outward normal (x) — points INTO the allowed region
    ny: float    # outward normal (y)


# ─────────────────────────────────────────────────────────
#  Base class
# ─────────────────────────────────────────────────────────

class CollisionAvoidanceBase(ABC):
    """
    Abstract base for all collision avoidance strategies.

    Subclasses must implement:
        _computeSafeVelocity(agent, neighbors, pref_vx, pref_vy) → (vx, vy)
    """

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        self._tau:           float = float(cfg.get("tau", 2.0))
        self._neighbor_dist: float = float(cfg.get("neighbor_dist", 5.0))
        self._max_neighbors: int   = int(cfg.get("max_neighbors", 10))
        self._safety_buffer: float = float(cfg.get("safety_buffer", 0.05))
        self._log = print
        self._logged_init = False

    # ═════════════════════════════════════════════════════
    #  PUBLIC — called by WorldNode every tick
    # ═════════════════════════════════════════════════════

    def step(
        self,
        world,
        preferred: Dict[int, Tuple[float, float, float]],
        t: float,
        dt: float,
    ) -> None:
        """
        Compute and apply safe velocities for all agents.

        Args:
            world:     WorldModel (reads poses/velocities, writes controls)
            preferred: {agentId: (vx, vy, omega)} from PathFollower
            t:         current sim time
            dt:        sim timestep
        """
        # Collect all agent states
        agents_2d = self._collectAgentStates(world)

        # For each agent that has a preferred velocity, compute safe velocity
        for agent_id, (pref_vx, pref_vy, pref_omega) in preferred.items():
            if agent_id not in agents_2d:
                continue

            me = agents_2d[agent_id]
            neighbors = self._findNeighbors(me, agents_2d)

            # Subclass computes the safe linear velocity
            safe_vx, safe_vy = self._computeSafeVelocity(
                me, neighbors, pref_vx, pref_vy
            )

            # Write to agent
            world.setAgentControl(
                agent_id,
                Twist(safe_vx, safe_vy, pref_omega),
                t=t,
            )

        if not self._logged_init:
            self._log(f"[{self.name()}] Initialized. "
                      f"tau={self._tau}, neighbor_dist={self._neighbor_dist}")
            self._logged_init = True

    # ═════════════════════════════════════════════════════
    #  ABSTRACT — subclasses implement this
    # ═════════════════════════════════════════════════════

    @abstractmethod
    def _computeSafeVelocity(
        self,
        agent: AgentState2D,
        neighbors: List[AgentState2D],
        pref_vx: float,
        pref_vy: float,
    ) -> Tuple[float, float]:
        """
        Given the agent, its neighbors, and the preferred velocity,
        return the safe velocity (vx, vy) that avoids collisions.
        """
        ...

    @abstractmethod
    def name(self) -> str:
        """Policy name for logging and metrics."""
        ...

    # ═════════════════════════════════════════════════════
    #  SHARED — neighbor collection and search
    # ═════════════════════════════════════════════════════

    def _collectAgentStates(self, world) -> Dict[int, AgentState2D]:
        """Build a dict of AgentState2D from WorldModel."""
        states = {}

        def _collect(agent):
            pose = agent.getPose()
            twist = agent.getTwist()
            states[agent.getAgentId()] = AgentState2D(
                agent_id=agent.getAgentId(),
                px=pose.x,
                py=pose.y,
                vx=twist.wx,
                vy=twist.wy,
                radius=agent._radius,
                max_speed=agent.getLimSpeed(),
            )

        world.forEachAgent(_collect)
        return states

    def _findNeighbors(
        self,
        me: AgentState2D,
        all_agents: Dict[int, AgentState2D],
    ) -> List[AgentState2D]:
        """
        Find agents within neighbor_dist of me, sorted by distance.
        Returns at most max_neighbors.
        """
        candidates = []

        for other_id, other in all_agents.items():
            if other_id == me.agent_id:
                continue

            dx = other.px - me.px
            dy = other.py - me.py
            dist_sq = dx * dx + dy * dy

            if dist_sq < self._neighbor_dist * self._neighbor_dist:
                candidates.append((dist_sq, other))

        # Sort by distance, take closest N
        candidates.sort(key=lambda x: x[0])
        return [c[1] for c in candidates[:self._max_neighbors]]

    # ═════════════════════════════════════════════════════
    #  SHARED — utility math
    # ═════════════════════════════════════════════════════

    @staticmethod
    def _dot(ax: float, ay: float, bx: float, by: float) -> float:
        return ax * bx + ay * by

    @staticmethod
    def _cross2d(ax: float, ay: float, bx: float, by: float) -> float:
        """2D cross product (scalar): a × b."""
        return ax * by - ay * bx

    @staticmethod
    def _length(x: float, y: float) -> float:
        return math.hypot(x, y)

    @staticmethod
    def _normalize(x: float, y: float) -> Tuple[float, float]:
        mag = math.hypot(x, y)
        if mag < 1e-12:
            return (0.0, 0.0)
        return (x / mag, y / mag)

    @staticmethod
    def _clamp_speed(vx: float, vy: float, max_speed: float) -> Tuple[float, float]:
        """Clamp velocity magnitude to max_speed."""
        speed = math.hypot(vx, vy)
        if speed <= max_speed or speed < 1e-12:
            return (vx, vy)
        s = max_speed / speed
        return (vx * s, vy * s)
