"""
NoAvoidance  —  S0 baseline policy.

Passes preferred velocity through unchanged.
Agents walk through each other. Collisions counted by MetricsCollector.
"""

from .CollisionAvoidanceBase import CollisionAvoidanceBase, AgentState2D
from typing import List, Tuple


class NoAvoidance(CollisionAvoidanceBase):

    def name(self) -> str:
        return "S0_NoAvoidance"

    def _computeSafeVelocity(
        self,
        agent: AgentState2D,
        neighbors: List[AgentState2D],
        pref_vx: float,
        pref_vy: float,
    ) -> Tuple[float, float]:
        # No modification — return preferred velocity as-is
        return (pref_vx, pref_vy)
