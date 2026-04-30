"""
NeighborIndex — uniform grid spatial hash for O(1) neighbor lookup.

Benchmark target: < 0.5 ms for 30 agents on 2.0 m cell size.
"""

from __future__ import annotations

import math
from typing import List

from .orca_solver import AgentState2D


class NeighborIndex:
    """
    Divides 2D space into uniform cells of *cell_size* metres.
    Agents are bucketed into their cell; query returns all agents
    in the ring of cells that overlap the query circle.
    """

    def __init__(self, cell_size: float = 2.0) -> None:
        if cell_size <= 0.0:
            raise ValueError(f"cell_size must be > 0, got {cell_size}")
        self._cell_size = cell_size
        self._grid: dict[tuple[int, int], list[AgentState2D]] = {}

    # ------------------------------------------------------------------ #

    def update(self, agents: List[AgentState2D]) -> None:
        """Rebuild the index from a fresh list of agent states. O(n)."""
        self._grid.clear()
        for agent in agents:
            key = self._cell(agent.px, agent.py)
            self._grid.setdefault(key, []).append(agent)

    def query(
        self, pos_x: float, pos_y: float, radius: float
    ) -> List[AgentState2D]:
        """
        Return all agents within *radius* metres of (pos_x, pos_y).
        Does NOT filter by agent_id — caller must exclude self.
        """
        span = int(math.ceil(radius / self._cell_size))
        cx0, cy0 = self._cell(pos_x, pos_y)
        r_sq = radius * radius
        results: list[AgentState2D] = []

        for dcx in range(-span, span + 1):
            for dcy in range(-span, span + 1):
                for agent in self._grid.get((cx0 + dcx, cy0 + dcy), ()):
                    dx = agent.px - pos_x
                    dy = agent.py - pos_y
                    if dx * dx + dy * dy <= r_sq:
                        results.append(agent)

        return results

    # ------------------------------------------------------------------ #

    def _cell(self, x: float, y: float) -> tuple[int, int]:
        return (int(math.floor(x / self._cell_size)),
                int(math.floor(y / self._cell_size)))
