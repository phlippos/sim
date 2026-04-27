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
from typing import Dict, List, Tuple

from Agent import Twist


# ─────────────────────────────────────────────────────────
#  Shared data types
# ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class AgentState2D:
    """Lightweight snapshot of one agent for avoidance computation."""
    agent_id:  int
    px:        float    # position x
    py:        float    # position y
    vx:        float    # current velocity x
    vy:        float    # current velocity y
    radius:    float    # collision radius
    max_speed: float    # speed cap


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
        self._tau:             float = float(cfg.get("tau",             0.8))
        self._neighbor_dist:   float = float(cfg.get("neighbor_dist",   3.0))
        self._max_neighbors:   int   = int(cfg.get("max_neighbors",     5))
        self._safety_buffer:   float = float(cfg.get("safety_buffer",   0.05))
        self._min_speed:       float = float(cfg.get("min_speed",       0.15))
        self._stall_threshold: float = float(cfg.get("stall_threshold", 1.0))
        self._stall_perturb:   float = float(cfg.get("stall_perturb",   0.05))
        self._reservation:     bool  = bool(cfg.get("reservation",      False))

        # Whether to apply face-to-face asymmetry injection (disabled for S0).
        self._use_asymmetry:   bool  = False

        self._log = print
        self._logged_init = False

        # Warm-up: skip avoidance computation on tick 0 to avoid reacting to
        # spawn-position overlaps before robots have had a chance to separate.
        self._step_count: int = 0

        # Stall tracking: agent_id → sim time when stall began.
        # _stall_since: safe_speed < min_speed  (used for corridor logging).
        # _zero_stall_since: safe_speed < 0.02  (strict "LP truly infeasible"
        # tracker used for injection — avoids firing on ORCA-slow-walked robots).
        self._stall_since: Dict[int, float] = {}
        self._zero_stall_since: Dict[int, float] = {}
        # Per-agent last time we emitted a corridor-stall log (rate-limit).
        self._last_corridor_log: Dict[int, float] = {}

        # Current sim time (updated at start of each step call).
        self._current_t: float = 0.0

        # Optional grid reference for corridor diagnostics (set via setGrid).
        self._grid = None

    def setGrid(self, grid) -> None:
        """Provide the GridMap so the avoidance layer can run corridor diagnostics."""
        self._grid = grid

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
        self._current_t = t

        # ── Warm-up: on tick 0 pass preferred velocities straight through ──
        if self._step_count == 0:
            for agent_id, (pref_vx, pref_vy, pref_omega) in preferred.items():
                world.setAgentControl(
                    agent_id, Twist(pref_vx, pref_vy, pref_omega), t=t
                )
            self._step_count += 1
            if not self._logged_init:
                self._log(
                    f"[{self.name()}] Initialized. "
                    f"tau={self._tau}, neighbor_dist={self._neighbor_dist}, "
                    f"max_neighbors={self._max_neighbors}, "
                    f"min_speed={self._min_speed}"
                )
                self._logged_init = True
            return

        self._step_count += 1

        # Collect all agent states once per tick.
        agents_2d = self._collectAgentStates(world)

        # ── FIX 1: Deterministic asymmetry injection (pre-LP, S1 only) ──────
        if self._use_asymmetry:
            preferred = self._injectFaceToFaceAsymmetry(agents_2d, preferred)

        # ── Per-agent avoidance ──────────────────────────────────────────────
        for agent_id, (pref_vx, pref_vy, pref_omega) in preferred.items():
            if agent_id not in agents_2d:
                continue

            me        = agents_2d[agent_id]
            neighbors = self._findNeighbors(me, agents_2d)

            # Subclass computes the safe linear velocity.
            safe_vx, safe_vy = self._computeSafeVelocity(
                me, neighbors, pref_vx, pref_vy
            )

            # ── Stall tracking (corridor diagnostic + injection gate) ────────
            pref_speed = math.hypot(pref_vx, pref_vy)
            safe_speed = math.hypot(safe_vx, safe_vy)
            if pref_speed > self._min_speed and safe_speed < self._min_speed:
                if agent_id not in self._stall_since:
                    self._stall_since[agent_id] = t
                self._maybeLogCorridorStall(agent_id, me, pref_speed, safe_speed, t)
            else:
                self._stall_since.pop(agent_id, None)
            # Strict zero-velocity stall: LP is truly infeasible (used by injection).
            if pref_speed > self._min_speed and safe_speed < 0.02:
                if agent_id not in self._zero_stall_since:
                    self._zero_stall_since[agent_id] = t
            else:
                self._zero_stall_since.pop(agent_id, None)

            # ── Write result ────────────────────────────────────────────────
            world.setAgentControl(
                agent_id,
                Twist(safe_vx, safe_vy, pref_omega),
                t=t,
            )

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
    #  FIX 1 — Face-to-face asymmetry injection
    # ═════════════════════════════════════════════════════

    def _injectFaceToFaceAsymmetry(
        self,
        agents_2d: Dict[int, "AgentState2D"],
        preferred: Dict[int, Tuple[float, float, float]],
    ) -> Dict[int, Tuple[float, float, float]]:
        """
        For each robot pair that is heading directly toward each other,
        inject a small deterministic lateral bias into the preferred velocity.

        Even-ID robots bias left (+), odd-ID robots bias right (−).
        This breaks the symmetric LP so ORCA/RVO/VO always find a non-zero
        solution instead of locking both robots at zero.

        Conditions (all must hold):
          dot(vel_i, vel_j) / (|vel_i||vel_j|) < -0.7   (opposing headings)
          dot(vel_i, pos_j−pos_i) / (|vel_i||pos_j−pos_i|) > 0.5  (approaching)
          distance(i, j) < 2.5 m
        """
        modified = dict(preferred)

        for i_id, (pref_vx, pref_vy, pref_omega) in preferred.items():
            me = agents_2d.get(i_id)
            if me is None:
                continue

            pref_speed = math.hypot(pref_vx, pref_vy)
            if pref_speed < 1e-6:
                continue

            # Only inject when ORCA has output essentially ZERO velocity for
            # >= stall_threshold seconds.  _zero_stall_since tracks strictly
            # safe_speed < 0.02 m/s (LP truly infeasible), preventing the
            # injection from firing on robots that ORCA is legitimately
            # slow-walking (safe=0.05-0.14) in congested areas.
            stall_start = self._zero_stall_since.get(i_id)
            if stall_start is None:
                continue
            if (self._current_t - stall_start) < self._stall_threshold:
                continue

            for j_id, other in agents_2d.items():
                if j_id == i_id:
                    continue

                dx = other.px - me.px
                dy = other.py - me.py
                dist = math.hypot(dx, dy)

                if dist > 2.5 or dist < 1e-6:
                    continue

                # Use j's PREFERRED velocity (not current), so the check fires
                # even when j has been clamped to zero by the avoidance LP on
                # the previous tick (the deadlocked-pair case).
                j_pref = preferred.get(j_id)
                if j_pref is None:
                    continue
                other_pvx, other_pvy = j_pref[0], j_pref[1]
                other_speed = math.hypot(other_pvx, other_pvy)
                if other_speed < 1e-6:
                    continue

                # Heading opposition: dot(norm(pref_i), norm(pref_j)) < -0.7
                dot_vel = (pref_vx * other_pvx + pref_vy * other_pvy) / (
                    pref_speed * other_speed
                )
                if dot_vel >= -0.7:
                    continue

                # Approach: dot(norm(pref_i), norm(pos_j − pos_i)) > 0.5
                approach_dot = (pref_vx * dx + pref_vy * dy) / (pref_speed * dist)
                if approach_dot <= 0.5:
                    continue

                # Face-to-face confirmed — inject lateral offset (fresh each frame)
                sign = 1 if (i_id % 2 == 0) else -1
                # 90° CCW rotation of (pref_vx, pref_vy) → (−pref_vy, pref_vx)
                lateral_x = -pref_vy * 0.25 * sign
                lateral_y =  pref_vx * 0.25 * sign
                modified[i_id] = (
                    pref_vx + lateral_x,
                    pref_vy + lateral_y,
                    pref_omega,
                )
                break  # one injection per robot per frame

        return modified

    # ═════════════════════════════════════════════════════
    #  SHARED — neighbor collection and search
    # ═════════════════════════════════════════════════════

    def _collectAgentStates(self, world) -> Dict[int, AgentState2D]:
        """Build a dict of AgentState2D from WorldModel."""
        states = {}

        def _collect(agent):
            pose  = agent.getPose()
            twist = agent.getTwist()
            states[agent.getAgentId()] = AgentState2D(
                agent_id  = agent.getAgentId(),
                px        = pose.x,
                py        = pose.y,
                vx        = twist.wx,
                vy        = twist.wy,
                radius    = agent._radius,
                max_speed = agent.getLimSpeed(),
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

            dx      = other.px - me.px
            dy      = other.py - me.py
            dist_sq = dx * dx + dy * dy

            if dist_sq < self._neighbor_dist * self._neighbor_dist:
                candidates.append((dist_sq, other))

        candidates.sort(key=lambda x: x[0])
        return [c[1] for c in candidates[:self._max_neighbors]]

    # ═════════════════════════════════════════════════════
    #  INTERNAL — corridor stall diagnostic
    # ═════════════════════════════════════════════════════

    def _maybeLogCorridorStall(
        self,
        agent_id: int,
        me: AgentState2D,
        pref_speed: float,
        safe_speed: float,
        t: float,
    ) -> None:
        """
        Log once per agent (and then at most every 5 s) when a robot stalls
        inside a corridor cell.  If the grid has no corridor info this is a no-op.
        """
        if self._grid is None:
            return

        stall_dur = t - self._stall_since.get(agent_id, t)
        if stall_dur < self._stall_threshold:
            return

        last_log = self._last_corridor_log.get(agent_id, -999.0)
        if t - last_log < 5.0:
            return

        cell = self._grid.worldToCell(me.px, me.py)
        if cell is None:
            return

        if not self._grid.isCorridor[cell.cy][cell.cx]:
            return

        self._log(
            f"[AVOIDANCE][CORRIDOR-STALL] t={t:.1f} agent {agent_id} "
            f"stalled {stall_dur:.1f}s in corridor ({cell.cx},{cell.cy}) "
            f"pref={pref_speed:.2f} safe={safe_speed:.2f} "
            f"reservation={'enabled' if self._reservation else 'disabled'}"
        )
        self._last_corridor_log[agent_id] = t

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
