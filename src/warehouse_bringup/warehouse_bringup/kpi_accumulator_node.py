"""
KPIAccumulatorNode — ROS2 wrapper that collects metrics from running nodes
and publishes KPISummary at 2 Hz, writing a CSV row on run_end.

Subscribes:
  /world/agents_state   → utilization, state distribution, gridlock support
  /orca/<id>/debug      → ttc_p5, min_dist_p5 (aggregated across agents)
  /telemetry/run_metadata (TRANSIENT_LOCAL) → run context
  /telemetry/run_end     → flush CSV
  /telemetry/order_event → order lifecycle timing
  /telemetry/deadlock_event → increment gridlock counter

Publishes:
  /telemetry/kpis  (KPISummary, 2 Hz)
"""

from __future__ import annotations

import csv
import json
import math
import os
import threading
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

import numpy as np

import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

from std_msgs.msg import String
from warehouse_msgs.msg import (
    AgentsStateArray,
    KPISummary,
    OrcaDebug,
    RunMetadata,
)


_TRANSIENT_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)


class KPIAccumulatorNode(Node):

    def __init__(self):
        super().__init__('kpi_accumulator')

        self.declare_parameter('num_agents', 5)
        self.declare_parameter('output_dir', '/tmp/warehouse_runs')

        self._num_agents = self.get_parameter('num_agents').value
        self._output_dir = self.get_parameter('output_dir').value

        self._lock = threading.Lock()
        self._cbg = ReentrantCallbackGroup()

        # Run context (filled by /telemetry/run_metadata)
        self._run_id: str = 'unknown'
        self._run_meta: Optional[dict] = None

        # KPI data structures
        self._ttc_samples: List[float] = []
        self._min_dist_samples: List[float] = []

        # Utilization: agent_id → {executing_s, total_s}
        self._exec_time: Dict[str, float] = defaultdict(float)
        self._total_time: Dict[str, float] = defaultdict(float)
        self._last_tick_stamp: Optional[float] = None
        self._agent_state: Dict[str, int] = {}

        # Order lifecycle (populated via /telemetry/order_event)
        self._t_spawned: Dict[str, float] = {}
        self._t_planned: Dict[str, float] = {}
        self._cycle_times: List[float] = []
        self._schedule_deviations: List[float] = []
        self._completed_count = 0

        # Gridlock counter (incremented by deadlock_detector)
        self._gridlock_count = 0

        self._t_start: float = 0.0  # set when RunMetadata received

        # ── Subscriptions ─────────────────────────────────────────────────────
        self._meta_sub = self.create_subscription(
            RunMetadata, '/telemetry/run_metadata',
            self._on_metadata, _TRANSIENT_QOS, callback_group=self._cbg)
        self._state_sub = self.create_subscription(
            AgentsStateArray, '/world/agents_state',
            self._on_agents_state, 10, callback_group=self._cbg)
        self._end_sub = self.create_subscription(
            String, '/telemetry/run_end',
            self._on_run_end, 10, callback_group=self._cbg)
        self._event_sub = self.create_subscription(
            String, '/telemetry/order_event',
            self._on_order_event, 10, callback_group=self._cbg)
        self._deadlock_sub = self.create_subscription(
            String, '/telemetry/deadlock_event',
            self._on_deadlock_event, 10, callback_group=self._cbg)

        # Subscribe to ORCA debug for each agent
        for i in range(self._num_agents):
            agent_id = f'agent_{i}'
            self.create_subscription(
                OrcaDebug, f'/orca/{agent_id}/debug',
                self._on_orca_debug, 10, callback_group=self._cbg)

        # ── Publisher ─────────────────────────────────────────────────────────
        self._kpi_pub = self.create_publisher(
            KPISummary, '/telemetry/kpis', 10)

        # 2 Hz publish timer
        self.create_timer(0.5, self._publish_kpis, callback_group=self._cbg)

        self.get_logger().info('KPIAccumulatorNode ready')

    # ══════════════════════════════════════════════════════════════════════════
    #  Subscription callbacks
    # ══════════════════════════════════════════════════════════════════════════

    def _on_metadata(self, msg: RunMetadata):
        with self._lock:
            self._run_id = msg.run_id
            self._run_meta = {
                'run_id': msg.run_id,
                'seed': msg.seed,
                'map_name': msg.map_name,
                # Use own parameter — avoids stale DDS-cached metadata from prior runs
                'num_agents': self._num_agents,
                'load_factor': msg.load_factor,
                'policy_tag': msg.policy_tag,
            }
            t_sec = msg.start_time.sec + msg.start_time.nanosec * 1e-9
            # Use the maximum (most recent) start_time — DDS may deliver stale
            # cached metadata from prior runs; the current run always has a
            # larger wall-clock timestamp.
            if t_sec > 1e6:
                self._t_start = max(self._t_start, t_sec)
            elif self._t_start == 0.0:
                self._t_start = self.get_clock().now().nanoseconds * 1e-9
        self.get_logger().info(
            f'[kpi] run metadata received: run_id={msg.run_id}')

    def _on_agents_state(self, msg: AgentsStateArray):
        now = self.get_clock().now().nanoseconds * 1e-9
        with self._lock:
            dt = 0.0
            if self._last_tick_stamp is not None:
                dt = max(0.0, now - self._last_tick_stamp)
            self._last_tick_stamp = now

            for s in msg.states:
                aid = f'agent_{s.agent_id}'
                self._total_time[aid] += dt
                if s.state == 1:  # EXECUTING
                    self._exec_time[aid] += dt
                self._agent_state[aid] = s.state

    def _on_orca_debug(self, msg: OrcaDebug):
        with self._lock:
            if msg.min_ttc < 9998.0:  # filter out sentinel infinity value
                self._ttc_samples.append(msg.min_ttc)
            for n in msg.active_neighbors:
                dist = math.sqrt(n.rel_px ** 2 + n.rel_py ** 2)
                self._min_dist_samples.append(dist)

    def _on_order_event(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        kind = payload.get('type')
        oid = payload.get('order_id', '')
        t = payload.get('t', 0.0)

        with self._lock:
            if kind == 'planned':
                self._t_planned[oid] = t
            elif kind == 'completed':
                dev = payload.get('deviation', 0.0)
                cyc = payload.get('cycle', 0.0)
                self._schedule_deviations.append(dev)
                self._cycle_times.append(cyc)
                self._completed_count += 1

    def _on_deadlock_event(self, msg: String):
        with self._lock:
            self._gridlock_count += 1

    def _on_run_end(self, msg: String):
        run_id = msg.data
        self.get_logger().info(f'[kpi] run_end received for run={run_id}')
        self._flush_csv(run_id)

    # ══════════════════════════════════════════════════════════════════════════
    #  KPI computation & publication
    # ══════════════════════════════════════════════════════════════════════════

    def _publish_kpis(self):
        with self._lock:
            ttc = list(self._ttc_samples)
            dists = list(self._min_dist_samples)
            cycles = list(self._cycle_times)
            devs = list(self._schedule_deviations)
            completed = self._completed_count
            gridlocks = self._gridlock_count
            run_id = self._run_id
            exec_t = dict(self._exec_time)
            total_t = dict(self._total_time)

        t_now = self.get_clock().now().nanoseconds * 1e-9
        elapsed_h = max((t_now - self._t_start) / 3600.0, 1e-9)

        msg = KPISummary()
        msg.run_id = run_id
        msg.throughput_orders_per_h = float(completed) / elapsed_h
        msg.cycle_time_p50 = (
            float(np.percentile(cycles, 50)) if cycles else 0.0)
        msg.cycle_time_p95 = (
            float(np.percentile(cycles, 95)) if cycles else 0.0)
        msg.ttc_p5 = (
            float(np.percentile(ttc, 5)) if len(ttc) >= 20 else 0.0)
        msg.min_dist_p5 = (
            float(np.percentile(dists, 5)) if len(dists) >= 20 else 0.0)
        msg.gridlock_count = gridlocks
        msg.schedule_adherence_mean_s = (
            float(np.mean(devs)) if devs else 0.0)
        msg.utilization_pct = self._mean_utilization(exec_t, total_t)
        self._kpi_pub.publish(msg)

    @staticmethod
    def _mean_utilization(exec_t: dict, total_t: dict) -> float:
        vals = []
        for aid, total in total_t.items():
            if total > 0:
                vals.append(exec_t.get(aid, 0.0) / total * 100.0)
        return float(np.mean(vals)) if vals else 0.0

    # ══════════════════════════════════════════════════════════════════════════
    #  CSV flush
    # ══════════════════════════════════════════════════════════════════════════

    def _flush_csv(self, run_id: str):
        with self._lock:
            meta = dict(self._run_meta) if self._run_meta else {}
            ttc = list(self._ttc_samples)
            dists = list(self._min_dist_samples)
            cycles = list(self._cycle_times)
            devs = list(self._schedule_deviations)
            completed = self._completed_count
            gridlocks = self._gridlock_count
            exec_t = dict(self._exec_time)
            total_t = dict(self._total_time)

        t_now = self.get_clock().now().nanoseconds * 1e-9
        elapsed_h = max((t_now - self._t_start) / 3600.0, 1e-9)

        row = {
            'run_id': meta.get('run_id', run_id),
            'seed': meta.get('seed', 0),
            'map_name': meta.get('map_name', ''),
            'num_agents': meta.get('num_agents', 0),
            'load_factor': meta.get('load_factor', 1.0),
            'policy_tag': meta.get('policy_tag', ''),
            'throughput': round(float(completed) / elapsed_h, 4),
            'cycle_p50': (
                round(float(np.percentile(cycles, 50)), 4) if cycles else 0.0),
            'cycle_p95': (
                round(float(np.percentile(cycles, 95)), 4) if cycles else 0.0),
            'ttc_p5': (
                round(float(np.percentile(ttc, 5)), 4)
                if len(ttc) >= 20 else 0.0),
            'min_dist_p5': (
                round(float(np.percentile(dists, 5)), 4)
                if len(dists) >= 20 else 0.0),
            'gridlock_count': gridlocks,
            'schedule_adherence_mean': (
                round(float(np.mean(devs)), 4) if devs else 0.0),
            'utilization_pct': round(
                self._mean_utilization(exec_t, total_t), 2),
        }

        out_dir = os.path.join(self._output_dir, run_id)
        os.makedirs(out_dir, exist_ok=True)
        csv_path = os.path.join(out_dir, 'kpis.csv')
        write_header = not os.path.exists(csv_path)
        with open(csv_path, 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if write_header:
                w.writeheader()
            w.writerow(row)
        self.get_logger().info(f'[kpi] CSV flushed → {csv_path}')


def main(args=None):
    rclpy.init(args=args)
    node = KPIAccumulatorNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
