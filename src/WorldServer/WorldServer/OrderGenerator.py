"""
OrderGenerator  –  creates orders over time and pushes them to MissionManager.

Pure Python class (no ROS2 dependency).  Called once per tick by WorldNode.

Generation modes (set in ScenarioConfig → orders.mode)
────────────────────────────────────────────────────────
  "poisson"        – Each tick, probability of a new order = λ·dt,
                     where λ = rate / 3600 (orders per second).
                     Realistic model of real warehouse demand.
                     Uses seeded RNG → reproducible across runs.

  "fixed_interval" – One order every orders.fixed_interval seconds.
                     Deterministic, useful for debugging/step tests.

  "burst"          – Dump orders.burst_count orders at once when
                     sim time crosses orders.burst_time.
                     Useful for stress-testing / saturation experiments.

  "bursty_poisson" – Background Poisson at λ_bg plus a burst of
                     burst_n orders every burst_interval_s seconds.
                     Total mean rate equals the regular "poisson" rate.
                     Tests whether S2 handles demand spikes better than S1.
                     Config fields: burst_interval_s (default 20s),
                                    burst_n (default 4 orders/burst).

For every order generated, a pickup station and a dropoff station are
chosen uniformly at random from the lists in the config (with replacement,
each pick is independent).

Usage
─────
    generator = OrderGenerator(config, stationRegistry)

    # in tick loop:
    new_orders = generator.update(t, dt, missionManager)
"""

from __future__ import annotations

import random
from typing import List

from ScenarioConfig import ScenarioConfig
from StationRegistry import StationRegistry


class OrderGenerator:

    def __init__(self, config: ScenarioConfig, registry: StationRegistry):
        self._cfg      = config
        self._registry = registry

        orders_cfg = config.orders
        scenario   = config.scenario

        # λ in orders/second
        self._lam: float = orders_cfg.rate / 180.0

        self._mode:           str   = orders_cfg.mode
        self._pickup_ids:     List[int] = list(orders_cfg.pickup_stations)
        self._dropoff_ids:    List[int] = list(orders_cfg.dropoff_stations)
        self._fixed_interval: float = orders_cfg.fixed_interval
        self._burst_count:    int   = orders_cfg.burst_count
        self._burst_time:     float = orders_cfg.burst_time
        # bursty_poisson params
        self._burst_interval_s: float = orders_cfg.burst_interval_s
        self._burst_n:          int   = orders_cfg.burst_n
        # Background λ = total λ minus burst contribution (guaranteed ≥ 0)
        burst_rate_per_s = self._burst_n / max(self._burst_interval_s, 1e-9)
        self._lam_bg: float = max(0.0, self._lam - burst_rate_per_s)

        # Seeded RNG — same seed → same order sequence every run
        self._rng = random.Random(scenario.seed ^ 0xDEAD)

        # State
        self._last_order_t:  float = 0.0   # used by fixed_interval
        self._burst_fired:   bool  = False  # used by burst
        self._next_burst_t:  float = self._burst_interval_s  # used by bursty_poisson

        self._total_generated: int = 0

        self._log = print

        # Validate that pickup / dropoff station IDs exist
        self._validateStations()

    # ═════════════════════════════════════════════════════
    #  Public API
    # ═════════════════════════════════════════════════════

    def update(self, t: float, dt: float, missionManager) -> int:
        """
        Called once per tick.  May create zero or more orders.

        Returns the number of orders created this tick.
        """
        if self._mode == "poisson":
            return self._updatePoisson(t, dt, missionManager)
        elif self._mode == "fixed_interval":
            return self._updateFixedInterval(t, dt, missionManager)
        elif self._mode == "burst":
            return self._updateBurst(t, missionManager)
        elif self._mode == "bursty_poisson":
            return self._updateBurstyPoisson(t, dt, missionManager)
        else:
            raise ValueError(f"[OrderGen] Unknown mode '{self._mode}'")

    @property
    def totalGenerated(self) -> int:
        return self._total_generated

    # ═════════════════════════════════════════════════════
    #  Mode implementations
    # ═════════════════════════════════════════════════════

    def _updatePoisson(self, t: float, dt: float, missionManager) -> int:
        """
        Poisson arrival process.

        For small dt, P(arrival in [t, t+dt]) ≈ λ·dt.
        For larger dt (or high λ), use Poisson sampling to allow
        multiple arrivals in one tick.
        """
        expected = self._lam * dt

        if expected < 0.1:
            # Fast path: at most one arrival per tick (probability = expected)
            if self._rng.random() < expected:
                self._emitOrder(t, missionManager)
                return 1
            return 0
        else:
            # Use Poisson draw to handle bursts (λ·dt ≥ 0.1)
            count = self._poissonDraw(expected)
            for _ in range(count):
                self._emitOrder(t, missionManager)
            return count

    def _updateFixedInterval(self, t: float, dt: float, missionManager) -> int:
        """Emit exactly one order every fixed_interval seconds."""
        if t - self._last_order_t >= self._fixed_interval:
            self._emitOrder(t, missionManager)
            self._last_order_t = t
            return 1
        return 0

    def _updateBurst(self, t: float, missionManager) -> int:
        """Emit burst_count orders at burst_time (once)."""
        if not self._burst_fired and t >= self._burst_time:
            for _ in range(self._burst_count):
                self._emitOrder(t, missionManager)
            self._burst_fired = True
            self._log(f"[OrderGen] Burst: emitted {self._burst_count} orders at t={t:.1f}s")
            return self._burst_count
        return 0

    def _updateBurstyPoisson(self, t: float, dt: float, missionManager) -> int:
        """Background Poisson at λ_bg plus periodic bursts of burst_n orders."""
        count = 0
        # Background Poisson component
        expected_bg = self._lam_bg * dt
        if expected_bg > 0.0:
            if expected_bg < 0.1:
                if self._rng.random() < expected_bg:
                    self._emitOrder(t, missionManager)
                    count += 1
            else:
                n = self._poissonDraw(expected_bg)
                for _ in range(n):
                    self._emitOrder(t, missionManager)
                count += n
        # Periodic burst component
        if t >= self._next_burst_t:
            for _ in range(self._burst_n):
                self._emitOrder(t, missionManager)
            count += self._burst_n
            self._next_burst_t += self._burst_interval_s
        return count

    # ═════════════════════════════════════════════════════
    #  Order emission
    # ═════════════════════════════════════════════════════

    def _emitOrder(self, t: float, missionManager) -> None:
        pickup_id  = self._rng.choice(self._pickup_ids)
        dropoff_id = self._rng.choice(self._dropoff_ids)

        order = missionManager.createOrder(
            t,
            pickup_goal  = pickup_id,
            dropoff_goal = dropoff_id,
        )
        self._total_generated += 1
        self._log(f"[OrderGen] t={t:.1f}s  order {order.order_id}: "
                  f"pickup={pickup_id} → dropoff={dropoff_id}  "
                  f"(total={self._total_generated})")

    # ═════════════════════════════════════════════════════
    #  Helpers
    # ═════════════════════════════════════════════════════

    def _poissonDraw(self, lam: float) -> int:
        """
        Draw a sample from Poisson(lam) using Knuth's algorithm.
        Efficient for lam < ~700.
        """
        import math
        L = math.exp(-lam)
        k = 0
        p = 1.0
        while p > L:
            k += 1
            p *= self._rng.random()
        return k - 1

    def _validateStations(self) -> None:
        if not self._pickup_ids:
            raise ValueError("[OrderGen] orders.pickup_stations is empty")
        if not self._dropoff_ids:
            raise ValueError("[OrderGen] orders.dropoff_stations is empty")
        for sid in self._pickup_ids:
            if not self._registry.hasStation(sid):
                raise ValueError(
                    f"[OrderGen] pickup_station {sid} not in StationRegistry")
        for sid in self._dropoff_ids:
            if not self._registry.hasStation(sid):
                raise ValueError(
                    f"[OrderGen] dropoff_station {sid} not in StationRegistry")

    def __repr__(self) -> str:
        return (f"OrderGenerator(mode={self._mode}, "
                f"rate={self._lam * 3600:.1f}/hr, "
                f"generated={self._total_generated})")
