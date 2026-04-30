"""
Shadow-validation tests for the ORCA solver.

These tests reproduce the core assertion of OrcaNode._log_shadow_validation():
  min_ttc(v_orca) > min_ttc(v_pref)

Two canonical scenarios are covered:
  1. Head-on: A→ ←B, symmetric approach along X axis.
  2. T-crossing: A moves along X, B approaches from Y at the intersection.
"""

import math

import pytest

from orca_solver import (
    AgentState2D,
    build_orca_plane,
    compute_ttc,
    solve_lp,
)

# Shared geometry parameters
_RADIUS = 0.3
_SAFETY_BUFFER = 0.05
_COMBINED_R = _RADIUS * 2.0 + _SAFETY_BUFFER  # 0.65 m
_MAX_SPEED = 1.5
_TAU = 2.0


def _min_ttc_with_velocity(agent_vx, agent_vy, own, neighbors):
    """Compute min TTC across all neighbors given a candidate agent velocity."""
    min_ttc = math.inf
    for nb in neighbors:
        ttc = compute_ttc(
            own.px, own.py, agent_vx, agent_vy,
            nb.px, nb.py, nb.vx, nb.vy,
            _COMBINED_R,
        )
        if ttc < min_ttc:
            min_ttc = ttc
    return min_ttc


def _orca_velocity(own, neighbors, pref_vx, pref_vy):
    """Run the full ORCA LP and return (vx, vy)."""
    planes = []
    for nb in neighbors:
        plane = build_orca_plane(own, nb, _TAU, _SAFETY_BUFFER)
        if plane is not None:
            planes.append(plane)
    if planes:
        return solve_lp(planes, pref_vx, pref_vy, _MAX_SPEED)
    return pref_vx, pref_vy


class TestHeadOn:
    """Two agents approaching each other head-on along the X axis."""

    def setup_method(self):
        self.own = AgentState2D(
            agent_id="agent_0",
            px=0.0, py=0.0,
            vx=_MAX_SPEED, vy=0.0,
            radius=_RADIUS, max_speed=_MAX_SPEED,
        )
        self.neighbor = AgentState2D(
            agent_id="agent_1",
            px=5.0, py=0.0,
            vx=-_MAX_SPEED, vy=0.0,
            radius=_RADIUS, max_speed=_MAX_SPEED,
        )
        self.pref_vx = _MAX_SPEED
        self.pref_vy = 0.0

    def test_pref_velocity_leads_to_collision(self):
        """With v_pref the agents will collide (TTC < tau)."""
        ttc = _min_ttc_with_velocity(
            self.pref_vx, self.pref_vy, self.own, [self.neighbor]
        )
        assert ttc < _TAU, f"Expected TTC < {_TAU}, got {ttc:.3f}"

    def test_orca_improves_ttc_over_pref(self):
        """ORCA velocity must yield strictly higher TTC than v_pref."""
        orca_vx, orca_vy = _orca_velocity(
            self.own, [self.neighbor], self.pref_vx, self.pref_vy
        )
        ttc_orca = _min_ttc_with_velocity(orca_vx, orca_vy, self.own, [self.neighbor])
        ttc_pref = _min_ttc_with_velocity(
            self.pref_vx, self.pref_vy, self.own, [self.neighbor]
        )
        assert ttc_orca > ttc_pref, (
            f"ORCA should improve TTC: orca={ttc_orca:.3f}s pref={ttc_pref:.3f}s"
        )

    def test_orca_velocity_within_max_speed(self):
        """ORCA velocity must not exceed max_speed."""
        orca_vx, orca_vy = _orca_velocity(
            self.own, [self.neighbor], self.pref_vx, self.pref_vy
        )
        speed = math.hypot(orca_vx, orca_vy)
        assert speed <= _MAX_SPEED + 1e-6, f"ORCA speed {speed:.3f} exceeds max {_MAX_SPEED}"

    def test_orca_improves_ttc_after_five_steps(self):
        """TTC improvement holds across 5 consecutive time steps."""
        own = self.own
        nb = self.neighbor
        dt = 0.1

        for _ in range(5):
            pref_vx = _MAX_SPEED if nb.px > own.px else -_MAX_SPEED
            pref_vy = 0.0

            orca_vx, orca_vy = _orca_velocity(own, [nb], pref_vx, pref_vy)
            ttc_orca = _min_ttc_with_velocity(orca_vx, orca_vy, own, [nb])
            ttc_pref = _min_ttc_with_velocity(pref_vx, pref_vy, own, [nb])

            assert ttc_orca >= ttc_pref, (
                f"ORCA regressed TTC at step: orca={ttc_orca:.3f} pref={ttc_pref:.3f}"
            )

            # Advance positions using v_orca
            own = AgentState2D(
                agent_id=own.agent_id,
                px=own.px + orca_vx * dt,
                py=own.py + orca_vy * dt,
                vx=orca_vx, vy=orca_vy,
                radius=own.radius, max_speed=own.max_speed,
            )
            nb = AgentState2D(
                agent_id=nb.agent_id,
                px=nb.px + nb.vx * dt,
                py=nb.py + nb.vy * dt,
                vx=nb.vx, vy=nb.vy,
                radius=nb.radius, max_speed=nb.max_speed,
            )


class TestTCrossing:
    """Agent A moves along X; agent B approaches from +Y toward the X axis."""

    def setup_method(self):
        self.own = AgentState2D(
            agent_id="agent_0",
            px=0.0, py=0.0,
            vx=_MAX_SPEED, vy=0.0,
            radius=_RADIUS, max_speed=_MAX_SPEED,
        )
        self.neighbor = AgentState2D(
            agent_id="agent_1",
            px=3.0, py=3.0,
            vx=0.0, vy=-_MAX_SPEED,
            radius=_RADIUS, max_speed=_MAX_SPEED,
        )
        self.pref_vx = _MAX_SPEED
        self.pref_vy = 0.0

    def test_orca_does_not_worsen_ttc(self):
        """ORCA must not produce a lower TTC than v_pref for a crossing scenario."""
        orca_vx, orca_vy = _orca_velocity(
            self.own, [self.neighbor], self.pref_vx, self.pref_vy
        )
        ttc_orca = _min_ttc_with_velocity(orca_vx, orca_vy, self.own, [self.neighbor])
        ttc_pref = _min_ttc_with_velocity(
            self.pref_vx, self.pref_vy, self.own, [self.neighbor]
        )
        assert ttc_orca >= ttc_pref - 1e-6, (
            f"ORCA worsened TTC in crossing: orca={ttc_orca:.3f}s pref={ttc_pref:.3f}s"
        )
