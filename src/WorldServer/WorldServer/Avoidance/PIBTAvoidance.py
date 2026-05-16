"""
PIBTAvoidance  —  Priority-based collision avoidance inspired by PIBT.

Unlike ORCA (symmetric, all agents processed simultaneously), PIBT processes
agents in strict priority order (lower agent_id = higher priority). Higher-
priority agents commit their velocities first; lower-priority agents treat
already-committed neighbors as fixed obstacles and take full avoidance
responsibility (instead of the 50/50 ORCA split).

This asymmetric responsibility:
  - Eliminates the symmetric deadlock that ORCA sometimes falls into
  - Guarantees that higher-priority agents are never deflected by lower-priority ones
  - Naturally breaks face-to-face symmetry without the stall-threshold gate

Reference: Okumura et al. "Priority Inheritance with Backtracking for
Iterative Multi-agent Path Finding." IJCAI 2019.

Mapping to this simulation:
  - Priority order: ascending agent_id  (agent 0 > agent 1 > ...)
  - Safe velocity computation: ORCA half-planes with asymmetric responsibility
  - Committed velocities: propagated within a single tick
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from Agent import Twist

from .CollisionAvoidanceBase import (
    CollisionAvoidanceBase, AgentState2D, HalfPlane
)
from .ORCAAvoidance import ORCAAvoidance


class PIBTAvoidance(ORCAAvoidance):
    """
    PIBT-inspired priority-based collision avoidance.

    Extends ORCAAvoidance with sequential priority processing:
      1. Sort agents by agent_id (ascending = higher priority).
      2. For each agent: build ORCA half-planes using *committed* velocities
         for already-processed (higher-priority) neighbors.
      3. For committed neighbors, responsibility factor = 1.0 (full); for
         not-yet-committed neighbors, responsibility factor = 0.5 (ORCA standard).
      4. Commit the result and move to the next agent.
    """

    def __init__(self, config: dict | None = None):
        super().__init__(config)
        self._use_asymmetry = False  # PIBT priority order breaks symmetry natively
        self._committed: Dict[int, Tuple[float, float]] = {}

    def name(self) -> str:
        return "S1_PIBT"

    # ═════════════════════════════════════════════════════
    #  Override step() for sequential priority processing
    # ═════════════════════════════════════════════════════

    def step(
        self,
        world,
        preferred: Dict[int, Tuple[float, float, float]],
        t: float,
        dt: float,
    ) -> None:
        self._current_t = t

        # Warm-up: pass preferred velocities straight through on tick 0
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
                    f"max_neighbors={self._max_neighbors}"
                )
                self._logged_init = True
            return

        self._step_count += 1
        self._committed.clear()

        # Collect all agent states once
        agents_2d = self._collectAgentStates(world)

        # Process agents in strict priority order: lower agent_id = higher priority
        for agent_id in sorted(preferred.keys()):
            if agent_id not in agents_2d:
                continue

            pref_vx, pref_vy, pref_omega = preferred[agent_id]
            me = agents_2d[agent_id]

            # Build neighbor list, substituting committed velocities for
            # already-committed (higher-priority) agents
            neighbors_pibt = self._buildPIBTNeighbors(me, agents_2d)

            # Build ORCA half-planes with asymmetric responsibility
            planes: List[HalfPlane] = []
            for other, is_committed in neighbors_pibt:
                plane = self._buildOrcaPlanePIBT(me, other, is_committed)
                if plane is not None:
                    planes.append(plane)

            if planes:
                safe_vx, safe_vy = self._solveLP(planes, pref_vx, pref_vy, me.max_speed)
            else:
                safe_vx, safe_vy = pref_vx, pref_vy

            safe_vx, safe_vy = self._clamp_speed(safe_vx, safe_vy, me.max_speed)
            self._committed[agent_id] = (safe_vx, safe_vy)

            # Stall tracking (same logic as base class)
            pref_speed = math.hypot(pref_vx, pref_vy)
            safe_speed = math.hypot(safe_vx, safe_vy)
            if pref_speed > self._min_speed and safe_speed < self._min_speed:
                self._stall_since.setdefault(agent_id, t)
                self._maybeLogCorridorStall(agent_id, me, pref_speed, safe_speed, t)
            else:
                self._stall_since.pop(agent_id, None)

            if pref_speed > self._min_speed and safe_speed < 0.02:
                self._zero_stall_since.setdefault(agent_id, t)
            else:
                self._zero_stall_since.pop(agent_id, None)

            world.setAgentControl(
                agent_id, Twist(safe_vx, safe_vy, pref_omega), t=t
            )

    # ═════════════════════════════════════════════════════
    #  PIBT-specific helpers
    # ═════════════════════════════════════════════════════

    def _buildPIBTNeighbors(
        self,
        me: AgentState2D,
        all_agents: Dict[int, AgentState2D],
    ) -> List[Tuple[AgentState2D, bool]]:
        """
        Find neighbors within neighbor_dist, substituting committed velocities
        for already-committed (higher-priority) agents.

        Returns list of (AgentState2D, is_committed) sorted by distance.
        """
        candidates: List[Tuple[float, AgentState2D, bool]] = []

        for other_id, other in all_agents.items():
            if other_id == me.agent_id:
                continue

            dx = other.px - me.px
            dy = other.py - me.py
            dist_sq = dx * dx + dy * dy

            if dist_sq >= self._neighbor_dist * self._neighbor_dist:
                continue

            is_committed = other_id in self._committed
            if is_committed:
                cvx, cvy = self._committed[other_id]
                neighbor = AgentState2D(
                    agent_id=other.agent_id,
                    px=other.px,
                    py=other.py,
                    vx=cvx,
                    vy=cvy,
                    radius=other.radius,
                    max_speed=other.max_speed,
                )
            else:
                neighbor = other

            candidates.append((dist_sq, neighbor, is_committed))

        candidates.sort(key=lambda x: x[0])
        return [(c[1], c[2]) for c in candidates[: self._max_neighbors]]

    def _buildOrcaPlanePIBT(
        self,
        agent: AgentState2D,
        other: AgentState2D,
        other_is_committed: bool,
    ) -> Optional[HalfPlane]:
        """
        ORCA half-plane with PIBT asymmetric responsibility:
          - other already committed (higher priority): responsibility = 1.0
            (I take full responsibility — other won't change course)
          - other not yet committed (lower priority):  responsibility = 0.5
            (standard ORCA split — both agents will adjust)
        """
        dpx = other.px - agent.px
        dpy = other.py - agent.py
        dist_sq = dpx * dpx + dpy * dpy
        dist = math.sqrt(dist_sq)

        combined_r = agent.radius + other.radius + self._safety_buffer
        combined_r_sq = combined_r * combined_r

        inv_tau = 1.0 / max(self._tau, 1e-6)

        rel_vx = agent.vx - other.vx
        rel_vy = agent.vy - other.vy

        u_x: float
        u_y: float
        n_x: float
        n_y: float

        if dist_sq > combined_r_sq:
            # Standard ORCA plane construction
            wx = rel_vx - dpx * inv_tau
            wy = rel_vy - dpy * inv_tau
            w_dist_sq = wx * wx + wy * wy
            w_dist = math.sqrt(w_dist_sq)
            w_dot_p = wx * dpx + wy * dpy
            tc_r = combined_r * inv_tau

            if w_dot_p < 0.0 and (w_dot_p * w_dot_p) > combined_r_sq * w_dist_sq:
                # Project onto truncation circle cap
                if w_dist < 1e-9:
                    return None
                u_x = (wx / w_dist) * tc_r - wx
                u_y = (wy / w_dist) * tc_r - wy
                n_x, n_y = self._normalize(wx, wy)
            else:
                # Project onto cone legs
                leg_sq = max(0.0, dist_sq - combined_r_sq)
                leg = math.sqrt(leg_sq)
                if leg < 1e-9:
                    return None
                cross = dpx * rel_vy - dpy * rel_vx
                if cross > 0.0:
                    leg_dx = (dpx * leg - dpy * combined_r) / dist_sq
                    leg_dy = (dpy * leg + dpx * combined_r) / dist_sq
                else:
                    leg_dx = (dpx * leg + dpy * combined_r) / dist_sq
                    leg_dy = (dpy * leg - dpx * combined_r) / dist_sq

                dot_leg = max(0.0, rel_vx * leg_dx + rel_vy * leg_dy)
                u_x = dot_leg * leg_dx - rel_vx
                u_y = dot_leg * leg_dy - rel_vy

                if cross > 0.0:
                    n_x, n_y = -leg_dy, leg_dx
                else:
                    n_x, n_y = leg_dy, -leg_dx
        else:
            # Overlapping: emergency separation
            if dist < 1e-6:
                n_x, n_y = 1.0, 0.0
                u_x = agent.max_speed * n_x - rel_vx
                u_y = agent.max_speed * n_y - rel_vy
            else:
                emergency_inv_tau = 1.0 / max(0.05, 1e-6)
                wx = rel_vx - dpx * emergency_inv_tau
                wy = rel_vy - dpy * emergency_inv_tau
                w_dist = math.hypot(wx, wy)
                emerg_r = combined_r * emergency_inv_tau
                if w_dist < 1e-9:
                    n_x = dpx / dist
                    n_y = dpy / dist
                    u_x = emerg_r * n_x
                    u_y = emerg_r * n_y
                else:
                    n_x = wx / w_dist
                    n_y = wy / w_dist
                    u_x = (emerg_r - w_dist) * n_x
                    u_y = (emerg_r - w_dist) * n_y

        # PIBT asymmetry: full responsibility for committed (higher-priority) agents
        responsibility = 1.0 if other_is_committed else 0.5

        return HalfPlane(
            px=agent.vx + u_x * responsibility,
            py=agent.vy + u_y * responsibility,
            nx=n_x,
            ny=n_y,
        )

    def _computeSafeVelocity(
        self,
        agent: AgentState2D,
        neighbors: List[AgentState2D],
        pref_vx: float,
        pref_vy: float,
    ) -> Tuple[float, float]:
        # step() is overridden; this abstract method is never called in practice.
        return (pref_vx, pref_vy)
