"""
VOAvoidance  —  basic Velocity Obstacle.

For each neighbor, compute the cone of velocities that lead to collision
within time τ. If preferred velocity is inside any cone, project it out.

The agent takes FULL responsibility for avoidance. Both agents in a pair
do full avoidance → total correction is 2x what's needed → overcorrection,
inefficient paths.

Reference: Fiorini & Shiller (1998), "Motion Planning in Dynamic Environments
           using Velocity Obstacles."
"""

from __future__ import annotations

import math
from typing import List, Tuple

from .CollisionAvoidanceBase import CollisionAvoidanceBase, AgentState2D


class VOAvoidance(CollisionAvoidanceBase):

    def __init__(self, config: dict | None = None):
        super().__init__(config)
        self._use_asymmetry = True

    def name(self) -> str:
        return "S1_VO"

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
            # Relative position: from me to other
            dpx = other.px - agent.px
            dpy = other.py - agent.py
            dist = math.hypot(dpx, dpy)

            combined_r = agent.radius + other.radius + self._safety_buffer

            if dist < 1e-6:
                # On top of each other — push in any direction
                safe_vx += 0.1
                continue

            if dist < combined_r:
                # Already overlapping — emergency: steer directly away
                away_x, away_y = self._normalize(-dpx, -dpy)
                escape_speed = agent.max_speed * 0.5
                safe_vx = away_x * escape_speed
                safe_vy = away_y * escape_speed
                continue

            # Relative velocity (what I intend minus what they're doing)
            rel_vx = safe_vx - other.vx
            rel_vy = safe_vy - other.vy

            # ── Check if relative velocity is inside the VO cone ──
            # VO is a truncated cone pointing from origin toward (dpx, dpy)
            # with half-angle = asin(combined_r / dist)
            # and truncated at time horizon tau

            inv_tau = 1.0 / max(self._tau, 1e-6)

            # Vector from truncation circle center to relative velocity
            # Truncation circle center: (dpx, dpy) * inv_tau
            tc_x = dpx * inv_tau
            tc_y = dpy * inv_tau
            tc_r = combined_r * inv_tau  # truncation circle radius

            # Relative velocity w.r.t. truncation center
            wx = rel_vx - tc_x
            wy = rel_vy - tc_y
            w_dist = math.hypot(wx, wy)

            # Check if inside the cone using leg test and cap test
            # Simplified: use the truncated VO formulation
            # If w_dist < tc_r, we're inside the truncation cap

            # Project relative position to unit direction
            dir_x = dpx / dist
            dir_y = dpy / dist

            # Signed projection of rel_vel onto the cone center line
            proj = rel_vx * dir_x + rel_vy * dir_y

            # Perpendicular distance from rel_vel to center line
            perp = abs(rel_vx * (-dir_y) + rel_vy * dir_x)

            # Cone half-angle tangent
            sin_alpha = combined_r / dist
            cos_alpha = math.sqrt(max(0.0, 1.0 - sin_alpha * sin_alpha))

            # At projection distance 'proj', the cone width is:
            # proj * tan(alpha) = proj * sin_alpha / cos_alpha
            if cos_alpha < 1e-6:
                # Very close, cone is nearly 180° — must avoid
                cone_width_at_proj = float("inf")
            else:
                cone_width_at_proj = abs(proj) * sin_alpha / cos_alpha

            # Inside the cone?
            inside_cone = (proj > 0.0 and perp < cone_width_at_proj)
            inside_cap = (w_dist < tc_r)
            inside_vo = inside_cone or inside_cap

            if not inside_vo:
                continue  # preferred is safe for this neighbor

            # ── Project out of VO: find nearest boundary point ──
            # Option 1: project onto truncation cap
            # Option 2: project onto left/right leg
            # Take the one with smallest displacement

            u_x, u_y = 0.0, 0.0

            if inside_cap:
                # Project onto truncation circle boundary
                if w_dist < 1e-9:
                    u_x = tc_r * dir_x
                    u_y = tc_r * dir_y
                else:
                    # Push outward from truncation center
                    u_x = (wx / w_dist) * tc_r - wx
                    u_y = (wy / w_dist) * tc_r - wy
            else:
                # Project onto nearest leg
                # Left leg direction (rotate dir by +alpha)
                leg_lx = dir_x * cos_alpha + dir_y * sin_alpha
                leg_ly = -dir_x * sin_alpha + dir_y * cos_alpha

                # Right leg direction (rotate dir by -alpha)
                leg_rx = dir_x * cos_alpha - dir_y * sin_alpha
                leg_ry = dir_x * sin_alpha + dir_y * cos_alpha

                # Project rel_vel onto each leg
                proj_l = rel_vx * leg_lx + rel_vy * leg_ly
                proj_r = rel_vx * leg_rx + rel_vy * leg_ry

                proj_l = max(0.0, proj_l)
                proj_r = max(0.0, proj_r)

                # Nearest point on left leg
                nl_x = proj_l * leg_lx
                nl_y = proj_l * leg_ly
                dl = math.hypot(rel_vx - nl_x, rel_vy - nl_y)

                # Nearest point on right leg
                nr_x = proj_r * leg_rx
                nr_y = proj_r * leg_ry
                dr = math.hypot(rel_vx - nr_x, rel_vy - nr_y)

                if dl < dr:
                    u_x = nl_x - rel_vx
                    u_y = nl_y - rel_vy
                else:
                    u_x = nr_x - rel_vx
                    u_y = nr_y - rel_vy

            # VO: agent takes FULL responsibility
            safe_vx += u_x
            safe_vy += u_y

        return self._clamp_speed(safe_vx, safe_vy, agent.max_speed)
