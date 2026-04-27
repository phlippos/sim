"""
Event record types for KPI tracking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class CollisionEvent:
    """Two agents overlapped (distance < collision threshold)."""
    t:        float
    agent_a:  int
    agent_b:  int
    distance: float
    pos_a:    Tuple[float, float]
    pos_b:    Tuple[float, float]


@dataclass
class GridlockEvent:
    """A group of 2+ agents mutually blocking each other for > threshold consecutive frames."""
    t_start:   float
    t_end:     float
    agent_ids: List[int]
    positions: List[Tuple[float, float]]
    duration:  float
