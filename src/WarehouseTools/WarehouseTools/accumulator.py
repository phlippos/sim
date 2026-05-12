"""
KPIAccumulator — streaming metrics collector for warehouse AMR experiments.

Called by WorldNode each tick. No ROS2 dependency.

Usage:
    from kpi_collector import KPIAccumulator

    kpi = KPIAccumulator(config={"output_dir": "results/"})

    # In tick loop:
    kpi.beginTick(t, dt)
    ... simulation work ...
    kpi.recordAgentStates(world)
    kpi.endTick(t)

    # Events from MissionManager:
    kpi.recordOrderCreated(order_id, t)
    kpi.recordOrderCompleted(order_id, agent_id, t)

    # End of run:
    kpi.printSummary()
    kpi.exportAll()
"""

from __future__ import annotations

import csv
import json
import math
import os
import time
from typing import Dict, List, Optional, Tuple

from WarehouseTools.stats import StreamingStat, PercentileTracker
from WarehouseTools.events import CollisionEvent, GridlockEvent


class KPIAccumulator:
    """
    Parameters
    ----------
    config : dict, optional
        "collision_radius_multiplier" : float (default 2.0)
        "gridlock_threshold_sec"      : float (default 10.0)
        "output_dir"                  : str   (default "results/")
    """

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        self._collision_mult:           float = float(cfg.get("collision_radius_multiplier", 2.0))
        self._gridlock_threshold:       int   = int(cfg.get("gridlock_threshold_frames", 30))
        self._gridlock_proximity_mult:  float = float(cfg.get("gridlock_proximity_mult", 1.5))
        self._output_dir:               str   = cfg.get("output_dir", "results/")

        # ── System ──
        self._frame_time = PercentileTracker()

        # ── Safety (per-tick minimums across all pairs) ──
        self._ttc_min_per_tick  = PercentileTracker()
        self._dist_min_per_tick = PercentileTracker()

        # ── Collisions ──
        self._collisions: List[CollisionEvent] = []
        self._collision_pairs_this_tick: set = set()

        # ── Gridlock ──
        self._blocked_since:  Dict[int, float] = {}   # agent_id → sim time first blocked
        self._blocked_frames: Dict[int, int]   = {}   # agent_id → consecutive blocked frame count
        self._gridlocks: List[GridlockEvent] = []

        # ── Order lifecycle ──
        self._order_created_at:  Dict[int, float] = {}
        self._order_assigned_at: Dict[int, float] = {}
        self._cycle_times = PercentileTracker()

        # ── Schedule adherence ──
        self._schedule_adherence = StreamingStat()  # |t_arrived - t_planned| per order

        # ── Throughput ──
        self._completed_count: int = 0
        self._completed_per_agent: Dict[int, int] = {}

        # ── Utilization ──
        self._time_executing: Dict[int, float] = {}
        self._time_total:     Dict[int, float] = {}

        # ── Density ──
        self._density_max_per_tick = PercentileTracker()

        # ── Station queue ──
        self._queue_wait_times = PercentileTracker()

        # ── Routing / replan ──
        self._replan_stationary:   int = 0   # triggered by stationary fallback
        self._replan_congestion:   int = 0   # triggered by proactive congestion lookahead
        self._no_alternative:      int = 0   # no detour found after replan attempt
        self._replan_per_agent:    Dict[int, int] = {}

        # ── Tick bookkeeping ──
        self._tick_count:     int   = 0
        self._sim_start_t:    Optional[float] = None
        self._sim_end_t:      float = 0.0
        self._wall_tick_start:float = 0.0
        self._dt:             float = 0.1

        # ── Per-tick CSV rows ──
        self._tick_rows: List[dict] = []
        # ── Per-tick × per-agent position rows (long format) ──
        self._agent_position_rows: List[dict] = []

        self._log = print

    # ═════════════════════════════════════════════════════
    #  TICK BOUNDARIES
    # ═════════════════════════════════════════════════════

    def beginTick(self, t: float, dt: float) -> None:
        """Call at the very start of _onTick, before any work."""
        self._wall_tick_start = time.perf_counter()
        self._dt = dt
        if self._sim_start_t is None:
            self._sim_start_t = t

    def endTick(self, t: float) -> None:
        """Call at the very end of _onTick, after publishing."""
        wall_ms = (time.perf_counter() - self._wall_tick_start) * 1000.0
        self._frame_time.push(wall_ms)
        self._sim_end_t = t
        self._tick_count += 1

    # ═════════════════════════════════════════════════════
    #  AGENT STATE RECORDING (once per tick)
    # ═════════════════════════════════════════════════════

    def recordAgentStates(self, world) -> None:
        """
        Collect per-tick metrics from all agents:
          pairwise distances, TTC, collisions, density, utilization, gridlock
        """
        agents = []

        def _collect(agent):
            agents.append({
                "id":    agent.getAgentId(),
                "px":    agent.getPose().x,
                "py":    agent.getPose().y,
                "vx":    agent.getTwist().wx,
                "vy":    agent.getTwist().wy,
                "r":     agent._radius,
                "state": agent.getState(),
            })

        world.forEachAgent(_collect)

        n = len(agents)
        t = self._sim_end_t

        # ── Pairwise: distance, TTC, collisions ──
        tick_min_dist = float("inf")
        tick_min_ttc  = float("inf")
        self._collision_pairs_this_tick.clear()

        # Warm-up: skip pairwise safety on tick 0 so spawn-position artefacts
        # (robots near charger cells that haven't moved yet) are not counted
        # as collisions or negative clearance.
        _run_pairwise = (self._tick_count >= 1)

        for i in range(n if _run_pairwise else 0):
            for j in range(i + 1, n):
                a, b = agents[i], agents[j]
                dx = b["px"] - a["px"]
                dy = b["py"] - a["py"]
                dist = math.hypot(dx, dy)
                clearance = dist - a["r"] - b["r"]

                if clearance < tick_min_dist:
                    tick_min_dist = clearance

                if clearance < 0.0:
                    self._log(
                        f"[KPI][OVERLAP] t={round(t,2)} "
                        f"agents ({a['id']},{b['id']}) "
                        f"pos=({a['px']:.3f},{a['py']:.3f}) "
                        f"vs ({b['px']:.3f},{b['py']:.3f}) "
                        f"dist={dist:.4f} "
                        f"r_a={a['r']:.3f} r_b={b['r']:.3f} "
                        f"clearance={clearance:.4f}"
                    )

                # Collision
                threshold = self._collision_mult * max(a["r"], b["r"])
                if dist < threshold:
                    pair = (min(a["id"], b["id"]), max(a["id"], b["id"]))
                    if pair not in self._collision_pairs_this_tick:
                        self._collision_pairs_this_tick.add(pair)
                        self._collisions.append(CollisionEvent(
                            t=t, agent_a=pair[0], agent_b=pair[1],
                            distance=dist,
                            pos_a=(a["px"], a["py"]),
                            pos_b=(b["px"], b["py"]),
                        ))

                # TTC
                ttc = self._computeTTC(a, b, dist, dx, dy)
                if ttc < tick_min_ttc:
                    tick_min_ttc = ttc

        if n >= 2 and _run_pairwise:
            self._dist_min_per_tick.push(tick_min_dist)
            self._ttc_min_per_tick.push(tick_min_ttc)

        # ── Density ──
        if agents:
            self._recordDensity(agents)

        # ── Utilization ──
        dt = self._dt
        for a in agents:
            aid = a["id"]
            self._time_total[aid] = self._time_total.get(aid, 0.0) + dt
            if a["state"] == 1:  # EXECUTING
                self._time_executing[aid] = self._time_executing.get(aid, 0.0) + dt

        # ── Gridlock ──
        self._detectGridlocks(agents, t)

        # ── Tick CSV row ──
        num_idle    = sum(1 for a in agents if a["state"] == 0)
        num_exec    = sum(1 for a in agents if a["state"] == 1)
        num_blocked = sum(1 for a in agents if a["state"] == 2)

        self._tick_rows.append({
            "tick":          self._tick_count,
            "sim_time":      round(t, 4),
            "frame_time_ms": round(self._frame_time._values[-1], 3)
                             if self._frame_time._values else 0.0,
            "min_dist": round(tick_min_dist, 4)             if (n >= 2 and _run_pairwise) else -1,
            "min_ttc":  round(min(tick_min_ttc, 9999.0), 4) if (n >= 2 and _run_pairwise) else -1,
            "num_idle":      num_idle,
            "num_exec":      num_exec,
            "num_blocked":   num_blocked,
            "completed":     self._completed_count,
        })

        for a in agents:
            self._agent_position_rows.append({
                "tick":     self._tick_count,
                "sim_time": round(t, 4),
                "agent_id": a["id"],
                "x":        round(a["px"], 4),
                "y":        round(a["py"], 4),
                "vx":       round(a["vx"], 4),
                "vy":       round(a["vy"], 4),
                "state":    a["state"],
            })

    # ═════════════════════════════════════════════════════
    #  EVENT RECORDING (called by other modules)
    # ═════════════════════════════════════════════════════

    def recordOrderCreated(self, order_id: int, t: float) -> None:
        self._order_created_at[order_id] = t

    def recordOrderAssigned(self, order_id: int, t: float) -> None:
        self._order_assigned_at[order_id] = t

    def recordOrderCompleted(self, order_id: int, agent_id: int, t: float) -> None:
        self._completed_count += 1
        self._completed_per_agent[agent_id] = (
            self._completed_per_agent.get(agent_id, 0) + 1
        )
        created_at = self._order_created_at.get(order_id)
        if created_at is not None:
            self._cycle_times.push(t - created_at)

    def recordQueueWait(self, agent_id: int, wait_seconds: float) -> None:
        self._queue_wait_times.push(wait_seconds)

    def recordReplan(self, agent_id: int, reason: str) -> None:
        """reason: 'stationary' or 'congestion'"""
        if reason == "stationary":
            self._replan_stationary += 1
        else:
            self._replan_congestion += 1
        self._replan_per_agent[agent_id] = self._replan_per_agent.get(agent_id, 0) + 1

    def recordNoAlternative(self, agent_id: int) -> None:
        self._no_alternative += 1

    def record_arrival(self, order_id: int, t_arrived: float, t_planned: float) -> None:
        """Record |t_arrived − t_planned| for schedule adherence tracking."""
        self._schedule_adherence.push(abs(t_arrived - t_planned))

    def schedule_adherence_mean(self) -> float:
        """Mean |t_arrived − t_planned| across all completed orders (seconds)."""
        return self._schedule_adherence.mean

    # ═════════════════════════════════════════════════════
    #  INTERNAL — TTC
    # ═════════════════════════════════════════════════════

    def _computeTTC(self, a: dict, b: dict,
                    dist: float, dx: float, dy: float) -> float:
        """
        Time-to-collision assuming linear velocity extrapolation.
        dx, dy point from a to b.
        Returns inf if diverging, 0 if already overlapping.
        """
        combined_r = a["r"] + b["r"]

        if dist < 1e-9:
            # Robots are on top of each other — already colliding,
            # not a meaningful "future" collision to measure.
            return float("inf")

        if dist <= combined_r:
            # Already overlapping — collision is happening now.
            # collision_count captures this; don't let it zero out TTC.
            return float("inf")

        # Relative velocity (a relative to b)
        dvx = a["vx"] - b["vx"]
        dvy = a["vy"] - b["vy"]

        # Closing speed: projection of relative velocity onto line a→b
        # Positive = agents approaching
        dir_x = dx / dist
        dir_y = dy / dist
        closing_speed = dvx * dir_x + dvy * dir_y

        if closing_speed <= 0.0:
            return float("inf")  # diverging or parallel

        return (dist - combined_r) / closing_speed

    # ═════════════════════════════════════════════════════
    #  INTERNAL — Density
    # ═════════════════════════════════════════════════════

    def _recordDensity(self, agents: list) -> None:
        """Max agents in any 1m × 1m cell (spatial hashing)."""
        cells: Dict[Tuple[int, int], int] = {}
        for a in agents:
            key = (int(math.floor(a["px"])), int(math.floor(a["py"])))
            cells[key] = cells.get(key, 0) + 1
        self._density_max_per_tick.push(float(max(cells.values())))

    # ═════════════════════════════════════════════════════
    #  INTERNAL — Gridlock detection
    # ═════════════════════════════════════════════════════

    def _detectGridlocks(self, agents: list, t: float) -> None:
        # Step 1: update per-agent frame counters and resolve open gridlocks on unblock.
        current_blocked_ids: set = set()
        for a in agents:
            aid = a["id"]
            if a["state"] == 2:  # BLOCKED
                self._blocked_frames[aid] = self._blocked_frames.get(aid, 0) + 1
                self._blocked_since.setdefault(aid, t)
                current_blocked_ids.add(aid)
            else:
                if aid in self._blocked_frames:
                    del self._blocked_frames[aid]
                if aid in self._blocked_since:
                    # Close any open gridlock event that includes this agent.
                    for g in self._gridlocks:
                        if g.t_end == 0.0 and aid in g.agent_ids:
                            g.t_end = t
                            g.duration = t - g.t_start
                    del self._blocked_since[aid]

        # Step 2: find agents that have been blocked long enough.
        long_blocked = [
            a for a in agents
            if a["id"] in current_blocked_ids
            and self._blocked_frames.get(a["id"], 0) >= self._gridlock_threshold
        ]
        if len(long_blocked) < 2:
            return

        # Step 3: union-find over long-blocked agents.
        # Two agents are adjacent when their current distance < (r_a + r_b) * proximity_mult.
        parent = {a["id"]: a["id"] for a in long_blocked}

        def _find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def _union(x, y):
            px, py = _find(x), _find(y)
            if px != py:
                parent[px] = py

        n = len(long_blocked)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = long_blocked[i], long_blocked[j]
                dx = a["px"] - b["px"]
                dy = a["py"] - b["py"]
                dist = math.hypot(dx, dy)
                if dist < (a["r"] + b["r"]) * self._gridlock_proximity_mult:
                    _union(a["id"], b["id"])

        # Step 4: collect components of size >= 2.
        from collections import defaultdict
        components: dict = defaultdict(list)
        for a in long_blocked:
            components[_find(a["id"])].append(a)

        for group in components.values():
            if len(group) < 2:
                continue

            group_ids = frozenset(a["id"] for a in group)

            # Skip if this exact group is already an open gridlock event.
            if any(g.t_end == 0.0 and frozenset(g.agent_ids) == group_ids
                   for g in self._gridlocks):
                continue

            t_start = min(self._blocked_since.get(aid, t) for aid in group_ids)
            positions = [(a["px"], a["py"]) for a in group]

            self._log(
                f"[KPI][GRIDLOCK] t={t:.2f} agents={sorted(group_ids)} "
                f"blocked_frames={[self._blocked_frames.get(aid,0) for aid in sorted(group_ids)]} "
                f"pos={[(round(p[0], 2), round(p[1], 2)) for p in positions]}"
            )

            self._gridlocks.append(GridlockEvent(
                t_start=t_start,
                t_end=0.0,
                agent_ids=sorted(group_ids),
                positions=positions,
                duration=t - t_start,
            ))

    # ═════════════════════════════════════════════════════
    #  END-OF-RUN SUMMARY
    # ═════════════════════════════════════════════════════

    def computeSummary(self) -> dict:
        """Compute all KPIs. Call at end of simulation."""
        duration = self._sim_end_t - (self._sim_start_t or 0.0)
        duration_h = duration / 3600.0 if duration > 0 else 1.0

        return {
            "run_info": {
                "tick_count":     self._tick_count,
                "sim_duration_s": round(duration, 2),
                "sim_start":      self._sim_start_t or 0.0,
                "sim_end":        self._sim_end_t,
            },

            "system": {
                "frame_time_p50_ms": round(self._frame_time.p50, 3),
                "frame_time_p95_ms": round(self._frame_time.p95, 3),
                "frame_time_p99_ms": round(self._frame_time.p99, 3),
            },

            "safety": {
                "ttc_p5":            round(self._ttc_min_per_tick.p5, 4),
                "ttc_p50":           round(self._ttc_min_per_tick.p50, 4),
                "min_distance_p5":   round(self._dist_min_per_tick.p5, 4),
                "min_distance_p50":  round(self._dist_min_per_tick.p50, 4),
                "collision_count":   len(self._collisions),
                "collision_free":    len(self._collisions) == 0,
                "gridlock_count":    len(self._gridlocks),
            },

            "operations": {
                "throughput_per_hour":        round(self._completed_count / duration_h, 2),
                "orders_created":             len(self._order_created_at),
                "orders_completed":           self._completed_count,
                "cycle_time_p50":             round(self._cycle_times.p50, 2),
                "cycle_time_p95":             round(self._cycle_times.p95, 2),
                "queue_time_p95":             round(self._queue_wait_times.p95, 2),
                "schedule_adherence_mean_s":  round(self._schedule_adherence.mean, 3),
            },

            "utilization": self._computeUtilization(),

            "quality": {
                "density_p95": round(self._density_max_per_tick.p95, 2),
                "gini":        round(self._computeGini(), 4),
            },

            "routing": {
                "replan_total":      self._replan_stationary + self._replan_congestion,
                "replan_stationary": self._replan_stationary,
                "replan_congestion": self._replan_congestion,
                "no_alternative":    self._no_alternative,
                "replan_per_agent_p50": round(self._computeReplanP50(), 1),
                "replan_per_agent_max": max(self._replan_per_agent.values(), default=0),
            },
        }

    def _computeUtilization(self) -> dict:
        per_agent = {}
        total_util = 0.0
        count = 0
        for aid in sorted(self._time_total.keys()):
            total = self._time_total.get(aid, 0.0)
            executing = self._time_executing.get(aid, 0.0)
            util = (executing / total * 100.0) if total > 0 else 0.0
            per_agent[aid] = round(util, 1)
            total_util += util
            count += 1
        return {
            "average_pct": round(total_util / count, 1) if count > 0 else 0.0,
            "per_agent":   per_agent,
        }

    def _computeReplanP50(self) -> float:
        vals = sorted(self._replan_per_agent.values())
        if not vals:
            return 0.0
        mid = len(vals) // 2
        return float(vals[mid]) if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2.0

    def _computeGini(self) -> float:
        """Gini coefficient: 0 = equal, 1 = one agent did everything."""
        values = list(self._completed_per_agent.values())
        if not values or sum(values) == 0:
            return 0.0
        n = len(values)
        values_sorted = sorted(values)
        total = sum(values)
        gini_sum = sum(
            (2 * (i + 1) - n - 1) * v
            for i, v in enumerate(values_sorted)
        )
        return gini_sum / (n * total)

    # ═════════════════════════════════════════════════════
    #  CSV / JSON EXPORT
    # ═════════════════════════════════════════════════════

    def exportTickCSV(self, path: str = None) -> str:
        path = path or os.path.join(self._output_dir, "tick_data.csv")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if not self._tick_rows:
            return path
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(self._tick_rows[0].keys()))
            w.writeheader()
            w.writerows(self._tick_rows)
        self._log(f"[KPI] Tick CSV: {path} ({len(self._tick_rows)} rows)")
        return path

    def exportEventCSV(self, path: str = None) -> str:
        path = path or os.path.join(self._output_dir, "events.csv")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sim_time", "event_type", "agent_a", "agent_b",
                        "distance", "data"])
            for c in self._collisions:
                w.writerow([c.t, "collision", c.agent_a, c.agent_b,
                            round(c.distance, 4), ""])
            for g in self._gridlocks:
                w.writerow([g.t_start, "gridlock",
                            "|".join(str(aid) for aid in g.agent_ids),
                            "", "", f"duration={g.duration:.2f}"])
        self._log(f"[KPI] Events CSV: {path} "
                  f"({len(self._collisions)} collisions, "
                  f"{len(self._gridlocks)} gridlocks)")
        return path

    def exportSummaryJSON(self, path: str = None) -> str:
        path = path or os.path.join(self._output_dir, "summary.json")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.computeSummary(), f, indent=2, default=str)
        self._log(f"[KPI] Summary JSON: {path}")
        return path

    def exportAgentPositionsCSV(self, path: str = None) -> str:
        path = path or os.path.join(self._output_dir, "agent_positions.csv")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if not self._agent_position_rows:
            return path
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(
                f, fieldnames=list(self._agent_position_rows[0].keys()))
            w.writeheader()
            w.writerows(self._agent_position_rows)
        self._log(f"[KPI] Positions CSV: {path} "
                  f"({len(self._agent_position_rows)} rows)")
        return path

    def exportAll(self, output_dir: str = None) -> dict:
        if output_dir:
            self._output_dir = output_dir
        return {
            "tick_csv":      self.exportTickCSV(),
            "event_csv":     self.exportEventCSV(),
            "summary_json":  self.exportSummaryJSON(),
            "positions_csv": self.exportAgentPositionsCSV(),
        }

    # ═════════════════════════════════════════════════════
    #  PRINT SUMMARY
    # ═════════════════════════════════════════════════════

    def printSummary(self) -> None:
        s = self.computeSummary()

        print("\n" + "=" * 60)
        print("  KPI SUMMARY")
        print("=" * 60)

        ri = s["run_info"]
        print(f"\n  Run: {ri['tick_count']} ticks, {ri['sim_duration_s']}s")

        sy = s["system"]
        print(f"\n  System:")
        print(f"    Frame time  p50={sy['frame_time_p50_ms']:.1f}ms  "
              f"p95={sy['frame_time_p95_ms']:.1f}ms  "
              f"p99={sy['frame_time_p99_ms']:.1f}ms")

        sa = s["safety"]
        print(f"\n  Safety:")
        print(f"    TTC p5={sa['ttc_p5']:.2f}s  p50={sa['ttc_p50']:.2f}s")
        print(f"    Min distance p5={sa['min_distance_p5']:.3f}m")
        print(f"    Collisions: {sa['collision_count']}")
        print(f"    Gridlocks:  {sa['gridlock_count']}")

        op = s["operations"]
        print(f"\n  Operations:")
        print(f"    Throughput: {op['throughput_per_hour']:.1f} orders/hour")
        print(f"    Completed:  {op['orders_completed']}")
        print(f"    Cycle time  p50={op['cycle_time_p50']:.1f}s  "
              f"p95={op['cycle_time_p95']:.1f}s")
        print(f"    Schedule adherence mean: {op['schedule_adherence_mean_s']:.2f}s")

        ut = s["utilization"]
        print(f"\n  Utilization: {ut['average_pct']:.1f}% average")

        qu = s["quality"]
        print(f"\n  Quality:")
        print(f"    Density p95: {qu['density_p95']:.1f}")
        print(f"    Gini: {qu['gini']:.3f}")

        print("=" * 60 + "\n")

    def __repr__(self):
        return (f"KPIAccumulator(ticks={self._tick_count}, "
                f"collisions={len(self._collisions)}, "
                f"completed={self._completed_count})")
