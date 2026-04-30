"""
Standalone ORCA half-plane LP solver.

Extracted from WorldServer/Avoidance/ORCAAvoidance.py and
CollisionAvoidanceBase.py — algorithm unchanged, no WorldServer deps.

Reference: van den Berg et al. (2011), IJRR.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class AgentState2D:
    agent_id: str
    px: float
    py: float
    vx: float
    vy: float
    radius: float
    max_speed: float


@dataclass(frozen=True)
class HalfPlane:
    px: float
    py: float
    nx: float
    ny: float


def compute_ttc(
    ax: float, ay: float, avx: float, avy: float,
    bx: float, by: float, bvx: float, bvy: float,
    combined_r: float,
) -> float:
    """Time-to-collision assuming constant velocities. Returns inf if no collision."""
    dpx = bx - ax
    dpy = by - ay
    dvx = avx - bvx
    dvy = avy - bvy

    a = dvx * dvx + dvy * dvy
    b = dpx * dvx + dpy * dvy
    c = dpx * dpx + dpy * dpy - combined_r * combined_r

    if c < 0.0:
        return 0.0  # already overlapping

    if a < 1e-12:
        return math.inf

    disc = b * b - a * c
    if disc < 0.0:
        return math.inf

    t = (b - math.sqrt(disc)) / a
    return t if t > 0.0 else math.inf


def _normalize(x: float, y: float) -> Tuple[float, float]:
    mag = math.hypot(x, y)
    if mag < 1e-9:
        return (0.0, 0.0)
    return (x / mag, y / mag)


def _clamp_speed(vx: float, vy: float, max_speed: float) -> Tuple[float, float]:
    speed = math.hypot(vx, vy)
    if speed > max_speed and speed > 0.0:
        s = max_speed / speed
        return (vx * s, vy * s)
    return (vx, vy)


def build_orca_plane(
    agent: AgentState2D,
    other: AgentState2D,
    tau: float,
    safety_buffer: float,
) -> Optional[HalfPlane]:
    """Build the ORCA half-plane for *agent* avoiding *other*."""
    dpx = other.px - agent.px
    dpy = other.py - agent.py
    dist_sq = dpx * dpx + dpy * dpy
    dist = math.sqrt(dist_sq)

    combined_r = agent.radius + other.radius + safety_buffer
    combined_r_sq = combined_r * combined_r
    inv_tau = 1.0 / max(tau, 1e-6)

    rel_vx = agent.vx - other.vx
    rel_vy = agent.vy - other.vy

    if dist_sq > combined_r_sq:
        wx = rel_vx - dpx * inv_tau
        wy = rel_vy - dpy * inv_tau
        w_dist_sq = wx * wx + wy * wy
        w_dist = math.sqrt(w_dist_sq)
        w_dot_p = wx * dpx + wy * dpy
        tc_r = combined_r * inv_tau

        if w_dot_p < 0.0 and (w_dot_p * w_dot_p) > combined_r_sq * w_dist_sq:
            if w_dist < 1e-9:
                return None
            u_x = (wx / w_dist) * tc_r - wx
            u_y = (wy / w_dist) * tc_r - wy
            n_x, n_y = _normalize(wx, wy)
        else:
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
        if dist < 1e-6:
            n_x, n_y = 1.0, 0.0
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

    return HalfPlane(
        px=agent.vx + u_x * 0.5,
        py=agent.vy + u_y * 0.5,
        nx=n_x,
        ny=n_y,
    )


def solve_lp(
    planes: List[HalfPlane],
    pref_vx: float,
    pref_vy: float,
    max_speed: float,
) -> Tuple[float, float]:
    """Incremental 2D LP: velocity closest to preferred satisfying all half-planes."""
    result_x = pref_vx
    result_y = pref_vy

    for i, plane in enumerate(planes):
        dx = result_x - plane.px
        dy = result_y - plane.py
        if plane.nx * dx + plane.ny * dy >= 0.0:
            continue

        line_dx = -plane.ny
        line_dy = plane.nx
        t_opt = (line_dx * (pref_vx - plane.px)
                 + line_dy * (pref_vy - plane.py))
        result_x = plane.px + t_opt * line_dx
        result_y = plane.py + t_opt * line_dy

        for j in range(i):
            pj = planes[j]
            ddx = result_x - pj.px
            ddy = result_y - pj.py
            if pj.nx * ddx + pj.ny * ddy >= 0.0:
                continue
            line_j_dx = -pj.ny
            line_j_dy = pj.nx
            denom = line_dx * line_j_dy - line_dy * line_j_dx
            if abs(denom) < 1e-9:
                continue
            t_j = (line_j_dx * (plane.py - pj.py)
                   - line_j_dy * (plane.px - pj.px)) / denom
            cross = line_dx * pj.ny - line_dy * pj.nx
            if cross > 0.0:
                if t_opt < t_j:
                    t_opt = t_j
            else:
                if t_opt > t_j:
                    t_opt = t_j
            result_x = plane.px + t_opt * line_dx
            result_y = plane.py + t_opt * line_dy

    return _clamp_speed(result_x, result_y, max_speed)
