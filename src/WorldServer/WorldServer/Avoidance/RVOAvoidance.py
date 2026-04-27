"""
RVOAvoidance  —  Reciprocal Velocity Obstacle.

Same cone geometry as VO, but the correction is split 50/50 between
the two agents. This eliminates the overcorrection of VO, but introduces
oscillation: both agents may pick the same side to avoid, then both
switch back next tick ("reciprocal dance").

Key difference from VO:
    VO:   safe_v = preferred + u          (full correction)
    RVO:  safe_v = preferred + u * 0.5    (half correction)

Reference: van den Berg et al. (2008), "Reciprocal Velocity Obstacles
           for Real-Time Multi-Agent Navigation."
"""

from __future__ import annotations

import math
from typing import List, Tuple

from .CollisionAvoidanceBase import CollisionAvoidanceBase, AgentState2D


class RVOAvoidance(CollisionAvoidanceBase):

    def __init__(self, config: dict | None = None):
        super().__init__(config)
        self._use_asymmetry = True

    def name(self) -> str:
        return "S1_RVO"

    def _computeSafeVelocity(
        self,
        agent: AgentState2D,
        neighbors: List[AgentState2D],
        pref_vx: float,
        pref_vy: float,
    ) -> Tuple[float, float]:

        if not neighbors:
            return (pref_vx, pref_vy)

        safe_vx, safe_vy = pref_vx, pref_vy

        for other in neighbors:
            dpx = other.px - agent.px
            dpy = other.py - agent.py
            dist = math.hypot(dpx, dpy)

            combined_r = agent.radius + other.radius + self._safety_buffer

            if dist < 1e-6:
                safe_vx += 0.1
                continue

            if dist < combined_r:
                # Already overlapping — emergency push (half responsibility)
                away_x, away_y = self._normalize(-dpx, -dpy)
                escape_speed = agent.max_speed * 0.3
                safe_vx += away_x * escape_speed
                safe_vy += away_y * escape_speed
                continue

            # ── RVO uses the average velocity as reference ──
            # Relative velocity for RVO:
            #   v_opt = 2 * v_pref - v_current  (the "optimistic" velocity)
            #   rel_v = v_opt - v_other
            # This shifts the cone so correction is naturally halved.

            opt_vx = 2.0 * safe_vx - agent.vx
            opt_vy = 2.0 * safe_vy - agent.vy

            rel_vx = opt_vx - other.vx
            rel_vy = opt_vy - other.vy

            # ── Same cone geometry as VO ──
            inv_tau = 1.0 / max(self._tau, 1e-6)

            dir_x = dpx / dist
            dir_y = dpy / dist

            sin_alpha = combined_r / dist
            cos_alpha = math.sqrt(max(0.0, 1.0 - sin_alpha * sin_alpha))

            # Truncation cap check
            tc_x = dpx * inv_tau
            tc_y = dpy * inv_tau
            tc_r = combined_r * inv_tau

            wx = rel_vx - tc_x
            wy = rel_vy - tc_y
            w_dist = math.hypot(wx, wy)

            # Cone check
            proj = rel_vx * dir_x + rel_vy * dir_y
            perp = abs(rel_vx * (-dir_y) + rel_vy * dir_x)

            if cos_alpha < 1e-6:
                cone_width = float("inf")
            else:
                cone_width = abs(proj) * sin_alpha / cos_alpha

            inside_cone = (proj > 0.0 and perp < cone_width)
            inside_cap = (w_dist < tc_r)

            if not (inside_cone or inside_cap):
                continue

            # ── Compute penetration vector u ──
            u_x, u_y = 0.0, 0.0

            if inside_cap:
                if w_dist < 1e-9:
                    u_x = tc_r * dir_x
                    u_y = tc_r * dir_y
                else:
                    u_x = (wx / w_dist) * tc_r - wx
                    u_y = (wy / w_dist) * tc_r - wy
            else:
                # Project onto legs
                leg_lx = dir_x * cos_alpha + dir_y * sin_alpha
                leg_ly = -dir_x * sin_alpha + dir_y * cos_alpha
                leg_rx = dir_x * cos_alpha - dir_y * sin_alpha
                leg_ry = dir_x * sin_alpha + dir_y * cos_alpha

                proj_l = max(0.0, rel_vx * leg_lx + rel_vy * leg_ly)
                proj_r = max(0.0, rel_vx * leg_rx + rel_vy * leg_ry)

                nl_x, nl_y = proj_l * leg_lx, proj_l * leg_ly
                nr_x, nr_y = proj_r * leg_rx, proj_r * leg_ry

                dl = math.hypot(rel_vx - nl_x, rel_vy - nl_y)
                dr = math.hypot(rel_vx - nr_x, rel_vy - nr_y)

                if dl < dr:
                    u_x = nl_x - rel_vx
                    u_y = nl_y - rel_vy
                else:
                    u_x = nr_x - rel_vx
                    u_y = nr_y - rel_vy

            # RVO: take HALF responsibility (the other agent takes the other half)
            safe_vx += u_x * 0.5
            safe_vy += u_y * 0.5

        return self._clamp_speed(safe_vx, safe_vy, agent.max_speed)
