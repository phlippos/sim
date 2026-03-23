"""
Streaming statistics primitives.

StreamingStat  — online mean / variance / min / max (Welford's algorithm)
PercentileTracker — stores values, computes percentiles on demand
"""

from __future__ import annotations

import math
from typing import List


class StreamingStat:
    """
    Online mean, variance, min, max, count.
    Welford's algorithm — numerically stable, single-pass.
    Memory: 5 floats, independent of sample count.
    """
    __slots__ = ("_n", "_mean", "_m2", "_min", "_max")

    def __init__(self):
        self._n:    int   = 0
        self._mean: float = 0.0
        self._m2:   float = 0.0
        self._min:  float = float("inf")
        self._max:  float = float("-inf")

    def push(self, x: float) -> None:
        self._n += 1
        delta = x - self._mean
        self._mean += delta / self._n
        delta2 = x - self._mean
        self._m2 += delta * delta2
        if x < self._min:
            self._min = x
        if x > self._max:
            self._max = x

    @property
    def count(self) -> int:
        return self._n

    @property
    def mean(self) -> float:
        return self._mean if self._n > 0 else 0.0

    @property
    def variance(self) -> float:
        return self._m2 / self._n if self._n > 1 else 0.0

    @property
    def std(self) -> float:
        return math.sqrt(self.variance)

    @property
    def min(self) -> float:
        return self._min if self._n > 0 else 0.0

    @property
    def max(self) -> float:
        return self._max if self._n > 0 else 0.0

    def to_dict(self) -> dict:
        return {
            "count": self._n,
            "mean":  round(self.mean, 6),
            "std":   round(self.std, 6),
            "min":   round(self.min, 6),
            "max":   round(self.max, 6),
        }


class PercentileTracker:
    """
    Stores all values in a list. Computes percentiles by sorting on demand.

    Memory: 8 bytes × N values.
    For 36,000 ticks (1 hour at 10 Hz) = 288 KB per tracker. Trivial.
    """
    __slots__ = ("_values", "_sorted", "_dirty")

    def __init__(self):
        self._values: List[float] = []
        self._sorted: List[float] = []
        self._dirty: bool = True

    def push(self, x: float) -> None:
        self._values.append(x)
        self._dirty = True

    def _ensureSorted(self) -> None:
        if self._dirty:
            self._sorted = sorted(self._values)
            self._dirty = False

    def percentile(self, p: float) -> float:
        """p in [0, 100]. Returns 0.0 if empty."""
        if not self._values:
            return 0.0
        self._ensureSorted()
        idx = int(math.ceil(p / 100.0 * len(self._sorted))) - 1
        idx = max(0, min(idx, len(self._sorted) - 1))
        return self._sorted[idx]

    @property
    def p5(self) -> float:
        return self.percentile(5)

    @property
    def p50(self) -> float:
        return self.percentile(50)

    @property
    def p95(self) -> float:
        return self.percentile(95)

    @property
    def p99(self) -> float:
        return self.percentile(99)

    @property
    def count(self) -> int:
        return len(self._values)

    @property
    def values(self) -> List[float]:
        return list(self._values)

    def to_dict(self, label: str = "") -> dict:
        prefix = f"{label}_" if label else ""
        return {
            f"{prefix}p5":    round(self.p5, 4),
            f"{prefix}p50":   round(self.p50, 4),
            f"{prefix}p95":   round(self.p95, 4),
            f"{prefix}p99":   round(self.p99, 4),
            f"{prefix}count": self.count,
        }
