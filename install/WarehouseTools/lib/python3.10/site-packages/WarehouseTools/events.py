"""
Event record types for KPI tracking.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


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
    """An agent was BLOCKED for longer than the gridlock threshold."""
    t_start:  float
    t_end:    float
    agent_id: int
    duration: float
