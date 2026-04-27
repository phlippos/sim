"""
ORCAAvoidance  —  Optimal Reciprocal Collision Avoidance.

Instead of projecting out of a cone (VO/RVO), ORCA creates a half-plane
constraint per neighbor. The safe velocity is found by solving a 2D linear
program: the velocity closest to preferred that satisfies ALL half-planes.

Why this eliminates oscillation:
    VO/RVO recompute the avoidance direction from scratch each tick, so
    agents can "change their mind" about which side to pass on.
    ORCA's half-planes create a fixed boundary — once an agent commits
    to passing on the left, the constraint keeps it there.

Reference: van den Berg et al. (2011), "Reciprocal n-Body Collision
           Avoidance." Robotics Research, Springer.
"""

from __future__ import annotations

import math
from typing import List, Tuple, Optional

from .CollisionAvoidanceBase import (
    CollisionAvoidanceBase, AgentState2D, HalfPlane
)


class ORCAAvoidance(CollisionAvoidanceBase):

    def __init__(self, config: dict | None = None):
        super().__init__(config)
        self._use_asymmetry = True

    def name(self) -> str:
        return "S1_ORCA"

    def _computeSafeVelocity(
        self,
        agent: AgentState2D,
        neighbors: List[AgentState2D],
        pref_vx: float,
        pref_vy: float,
    ) -> Tuple[float, float]:

        if not neighbors:
            return (pref_vx, pref_vy)

        # Build half-plane constraints from all neighbors
        planes: List[HalfPlane] = []

        for other in neighbors:
            plane = self._buildOrcaPlane(agent, other)
            if plane is not None:
                planes.append(plane)

        if not planes:
            return (pref_vx, pref_vy)

        # Solve LP: find velocity closest to preferred that satisfies all planes.
        # Minimum speed enforcement is handled by CollisionAvoidanceBase.step().
        vx, vy = self._solveLP(planes, pref_vx, pref_vy, agent.max_speed)
        return (vx, vy)

    # ═════════════════════════════════════════════════════
    #  Half-plane construction (one per neighbor)
    # ═════════════════════════════════════════════════════

    def _buildOrcaPlane(
        self, agent: AgentState2D, other: AgentState2D
    ) -> Optional[HalfPlane]:
        """
        Compute the ORCA half-plane for agent avoiding other.

        1. Find the penetration vector u (shortest escape from VO boundary)
        2. Half-plane point  = current_vel + u/2  (split responsibility)
        3. Half-plane normal = direction of u (points outward from VO)
        """
        dpx = other.px - agent.px
        dpy = other.py - agent.py
        dist_sq = dpx * dpx + dpy * dpy
        dist = math.sqrt(dist_sq)

        combined_r = agent.radius + other.radius + self._safety_buffer
        combined_r_sq = combined_r * combined_r

        inv_tau = 1.0 / max(self._tau, 1e-6)

        # Relative velocity (my current - their current)
        rel_vx = agent.vx - other.vx
        rel_vy = agent.vy - other.vy

        if dist_sq > combined_r_sq:
            # ── Not overlapping: standard ORCA ──

            # Vector from truncation circle center to relative velocity
            # Truncation circle: center at (dpx, dpy) * inv_tau
            #                    radius = combined_r * inv_tau
            wx = rel_vx - dpx * inv_tau
            wy = rel_vy - dpy * inv_tau
            w_dist_sq = wx * wx + wy * wy
            w_dist = math.sqrt(w_dist_sq)

            # Dot product of w with relative position
            w_dot_p = wx * dpx + wy * dpy

            tc_r = combined_r * inv_tau

            if w_dot_p < 0.0 and (w_dot_p * w_dot_p) > combined_r_sq * w_dist_sq:
                # Project onto truncation circle (cap)
                if w_dist < 1e-9:
                    return None
                # u points from rel_vel to nearest point on cap boundary
                u_x = (wx / w_dist) * tc_r - wx
                u_y = (wy / w_dist) * tc_r - wy
                n_x, n_y = self._normalize(wx, wy)
            else:
                # Project onto cone legs
                leg_sq = dist_sq - combined_r_sq
                if leg_sq < 0.0:
                    leg_sq = 0.0
                leg = math.sqrt(leg_sq)

                if leg < 1e-9:
                    return None

                # Determine which leg (left or right)
                # Cross product of (dpx,dpy) with (rel_vx,rel_vy)
                cross = dpx * rel_vy - dpy * rel_vx

                if cross > 0.0:
                    # Left leg
                    # Leg direction rotated from relative position
                    leg_dx = (dpx * leg - dpy * combined_r) / dist_sq
                    leg_dy = (dpy * leg + dpx * combined_r) / dist_sq
                else:
                    # Right leg
                    leg_dx = (dpx * leg + dpy * combined_r) / dist_sq
                    leg_dy = (dpy * leg - dpx * combined_r) / dist_sq

                # Project relative velocity onto leg
                dot_leg = rel_vx * leg_dx + rel_vy * leg_dy
                dot_leg = max(0.0, dot_leg)

                proj_x = dot_leg * leg_dx
                proj_y = dot_leg * leg_dy

                u_x = proj_x - rel_vx
                u_y = proj_y - rel_vy

                # Normal: perpendicular to leg, pointing outward
                if cross > 0.0:
                    n_x = -leg_dy
                    n_y = leg_dx
                else:
                    n_x = leg_dy
                    n_y = -leg_dx

        else:
            # ── Overlapping: emergency ──
            # Use a very short time horizon to push apart quickly
            if dist < 1e-6:
                # Exactly on top: arbitrary direction
                n_x, n_y = 1.0, 0.0
                u_x = agent.max_speed * n_x - rel_vx
                u_y = agent.max_speed * n_y - rel_vy
            else:
                emergency_inv_tau = 1.0 / max(0.05, 1e-6)  # very short horizon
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

        # ORCA half-plane: point = my_vel + u/2, normal = n
        # "Stay on the side of this line that is away from the VO"
        plane_px = agent.vx + u_x * 0.5
        plane_py = agent.vy + u_y * 0.5

        return HalfPlane(px=plane_px, py=plane_py, nx=n_x, ny=n_y)

    # ═════════════════════════════════════════════════════
    #  2D Linear Program solver
    # ═════════════════════════════════════════════════════

    def _solveLP(
        self,
        planes: List[HalfPlane],
        pref_vx: float, pref_vy: float,
        max_speed: float,
    ) -> Tuple[float, float]:
        """
        Find the velocity closest to (pref_vx, pref_vy) that:
          1. Satisfies all half-plane constraints
          2. Has magnitude ≤ max_speed

        Uses the incremental LP algorithm from the ORCA paper:
          - Process planes one by one
          - If current optimum satisfies the new plane, continue
          - Otherwise, project onto the plane's boundary line
          - Then re-check all previous planes for feasibility

        Runs in O(n) expected time for n planes.
        """
        result_x = pref_vx
        result_y = pref_vy

        for i, plane in enumerate(planes):
            # Check if current result satisfies this plane
            # Condition: dot(normal, result - point) >= 0
            dx = result_x - plane.px
            dy = result_y - plane.py

            if plane.nx * dx + plane.ny * dy >= 0.0:
                continue  # satisfied, move on

            # Not satisfied: project onto this plane's boundary line
            # The boundary line passes through (plane.px, plane.py)
            # with direction perpendicular to normal

            # Line direction (tangent to half-plane boundary)
            line_dx = -plane.ny
            line_dy = plane.nx

            # Project preferred velocity onto the line
            t_opt = (line_dx * (pref_vx - plane.px)
                     + line_dy * (pref_vy - plane.py))

            result_x = plane.px + t_opt * line_dx
            result_y = plane.py + t_opt * line_dy

            # Now re-check all previous planes (0..i-1)
            for j in range(i):
                pj = planes[j]

                # Check if result satisfies plane j
                ddx = result_x - pj.px
                ddy = result_y - pj.py
                if pj.nx * ddx + pj.ny * ddy >= 0.0:
                    continue

                # Doesn't satisfy plane j either.
                # Find intersection of plane i's line with plane j's line
                # Then clamp along plane i's line

                line_j_dx = -pj.ny
                line_j_dy = pj.nx

                # Cramer's rule for intersection
                denom = line_dx * line_j_dy - line_dy * line_j_dx

                if abs(denom) < 1e-9:
                    # Parallel planes — if conflicting, infeasible for this pair
                    # Just keep current result
                    continue

                # t parameter along plane i's line where plane j's boundary crosses
                t_j = (line_j_dx * (plane.py - pj.py)
                       - line_j_dy * (plane.px - pj.px)) / denom

                # Plane j's normal tells us which side is valid
                # The valid region on plane i's line is t >= t_j (or t <= t_j)
                # depending on normal direction

                cross = line_dx * pj.ny - line_dy * pj.nx

                if cross > 0.0:
                    # Valid region: t >= t_j
                    if t_opt < t_j:
                        t_opt = t_j
                else:
                    # Valid region: t <= t_j
                    if t_opt > t_j:
                        t_opt = t_j

                result_x = plane.px + t_opt * line_dx
                result_y = plane.py + t_opt * line_dy

        # Clamp to max speed
        return self._clamp_speed(result_x, result_y, max_speed)
