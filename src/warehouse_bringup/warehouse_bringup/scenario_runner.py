"""
ScenarioRunner — drives the simulation by spawning orders at a controlled
rate, randomly blocking/unblocking cells, and signalling run start/end.
"""

from __future__ import annotations

import csv
import json
import os
import signal
import threading
import time
from collections import deque
from typing import Dict, List, Optional, Tuple

import numpy as np

import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import OccupancyGrid, Path
from std_msgs.msg import String

from warehouse_msgs.msg import (
    AgentState as AgentStateMsg,
    AgentsStateArray,
    GridCell,
    KPISummary,
    MapChange,
    Order,
    RunMetadata,
    StartGoal,
)
from warehouse_srvs.srv import AllocateTasks, PlanPaths, ReservationRelease


_TRANSIENT_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)


class ScenarioRunner(Node):

    def __init__(self):
        super().__init__('scenario_runner')

        # ── Parameters ────────────────────────────────────────────────────────
        self.declare_parameter('seed', 42)
        self.declare_parameter('num_agents', 5)
        self.declare_parameter('num_orders', 20)
        self.declare_parameter('order_spawn_interval_s', 3.0)
        self.declare_parameter('load_factor', 1.0)
        self.declare_parameter('map_name', 'warehouse_a')
        self.declare_parameter('policy_tag', 'full')
        self.declare_parameter('dynamic_blocks', True)
        self.declare_parameter('block_interval_s', 15.0)
        self.declare_parameter('block_duration_s', 8.0)
        self.declare_parameter('run_duration_s', 120.0)
        self.declare_parameter('output_dir', '/tmp/warehouse_runs')
        self.declare_parameter('use_router', True)
        self.declare_parameter('use_orca', True)

        self._seed = self.get_parameter('seed').value
        self._num_agents = self.get_parameter('num_agents').value
        self._num_orders = self.get_parameter('num_orders').value
        self._spawn_interval = self.get_parameter('order_spawn_interval_s').value
        self._load_factor = self.get_parameter('load_factor').value
        self._map_name = self.get_parameter('map_name').value
        self._policy_tag = self.get_parameter('policy_tag').value
        self._dynamic_blocks = self.get_parameter('dynamic_blocks').value
        self._block_interval = self.get_parameter('block_interval_s').value
        self._block_duration = self.get_parameter('block_duration_s').value
        self._run_duration = self.get_parameter('run_duration_s').value
        self._output_dir = self.get_parameter('output_dir').value
        self._use_router = self.get_parameter('use_router').value
        self._use_orca   = self.get_parameter('use_orca').value

        self._run_id = (
            f'{self._policy_tag}_{self._map_name}_s{self._seed}'
        )
        self._rng = np.random.default_rng(self._seed)

        # ── Shared state (protected by _lock) ─────────────────────────────────
        self._lock = threading.Lock()
        self._map: Optional[OccupancyGrid] = None
        self._free_cells: List[Tuple[int, int]] = []

        # order_queue entries: {str_id, num_id, pick:(cx,cy), drop:(cx,cy)}
        self._order_queue: deque = deque()
        self._order_retry: Dict[str, int] = {}

        # Numeric order_id (uint32) → string id ("o0","o1"...)
        self._num_to_str: Dict[int, str] = {}

        # Active: str_id → {agent_id, t_planned}
        self._active_orders: Dict[str, dict] = {}
        # agent_id (str) → order str_id
        self._agent_order: Dict[str, str] = {}
        # agent_id → last AgentState.state value
        self._agent_last_state: Dict[str, int] = {}
        # agent_id → (world_x, world_y)
        self._agent_poses: Dict[str, Tuple[float, float]] = {}

        # Timing
        self._t_spawned: Dict[str, float] = {}

        # KPI accumulators
        self._completed = 0
        self._in_flight: set = set()
        self._cycle_times: List[float] = []
        self._schedule_deviations: List[float] = []

        self._spawning_active = True
        self._run_finished = False
        self._t_start: float = 0.0  # set when run actually starts

        # Publishers cache for per-agent path topics (baseline mode)
        self._path_pubs: dict = {}

        # ── Callback group (allows blocking service calls from timers) ─────────
        self._cbg = ReentrantCallbackGroup()

        # ── Publishers ────────────────────────────────────────────────────────
        self._meta_pub = self.create_publisher(
            RunMetadata, '/telemetry/run_metadata', _TRANSIENT_QOS)
        self._run_end_pub = self.create_publisher(
            String, '/telemetry/run_end', 10)
        self._map_change_pub = self.create_publisher(
            MapChange, '/world/map_changes', 10)
        self._kpi_pub = self.create_publisher(
            KPISummary, '/telemetry/kpis', 10)
        self._event_pub = self.create_publisher(
            String, '/telemetry/order_event', 10)

        # ── Subscriptions ─────────────────────────────────────────────────────
        self._map_sub = self.create_subscription(
            OccupancyGrid, '/map', self._on_map,
            _TRANSIENT_QOS, callback_group=self._cbg)
        self._state_sub = self.create_subscription(
            AgentsStateArray, '/world/agents_state',
            self._on_agents_state, 10, callback_group=self._cbg)

        # ── Service clients ───────────────────────────────────────────────────
        self._alloc_cli = self.create_client(
            AllocateTasks, '/allocate_tasks', callback_group=self._cbg)
        self._plan_cli = self.create_client(
            PlanPaths, '/plan_paths', callback_group=self._cbg)
        self._release_cli = self.create_client(
            ReservationRelease, '/reservation/release',
            callback_group=self._cbg)

        # ── Init timer — waits for map, then starts everything ────────────────
        self._init_timer = self.create_timer(
            0.5, self._init_check, callback_group=self._cbg)

        self.get_logger().info(
            f'[runner] run={self._run_id} waiting for /map … '
            f'(use_router={self._use_router} use_orca={self._use_orca})')

    # ══════════════════════════════════════════════════════════════════════════
    #  Initialisation
    # ══════════════════════════════════════════════════════════════════════════

    def _init_check(self):
        with self._lock:
            ready = (self._map is not None) and (len(self._free_cells) >= 2)
        if not ready:
            return

        self._init_timer.cancel()
        self._wait_for_services()
        self._generate_orders()
        self._publish_metadata()

        interval = self._spawn_interval / max(float(self._load_factor), 0.01)
        self._spawn_timer = self.create_timer(
            interval, self._spawn_tick, callback_group=self._cbg)

        self._block_timer = None
        if self._dynamic_blocks:
            self._block_timer = self.create_timer(
                self._block_interval, self._block_tick, callback_group=self._cbg)

        self._kpi_timer = self.create_timer(
            0.5, self._publish_kpis, callback_group=self._cbg)
        self._end_timer = self.create_timer(
            self._run_duration, self._end_run, callback_group=self._cbg)

        self._t_start = self.get_clock().now().nanoseconds * 1e-9
        self.get_logger().info(f'[runner] run={self._run_id} started')

    def _wait_for_services(self):
        if not self._use_router:
            return
        for cli, name in [
            (self._alloc_cli, '/allocate_tasks'),
            (self._plan_cli, '/plan_paths'),
        ]:
            if not cli.wait_for_service(timeout_sec=10.0):
                self.get_logger().warn(
                    f'[runner] service {name} not ready after 10 s')

    def _generate_orders(self):
        with self._lock:
            cells = list(self._free_cells)
        n = len(cells)
        now = self.get_clock().now().nanoseconds * 1e-9
        for i in range(self._num_orders):
            pick_i = int(self._rng.integers(0, n))
            drop_i = int(self._rng.integers(0, n - 1))
            if drop_i >= pick_i:
                drop_i += 1
            str_id = f'o{i}'
            self._num_to_str[i] = str_id
            self._t_spawned[str_id] = now
            self._order_queue.append({
                'str_id': str_id,
                'num_id': i,
                'pick': cells[pick_i],
                'drop': cells[drop_i],
            })

    def _publish_metadata(self):
        msg = RunMetadata()
        msg.run_id = self._run_id
        msg.seed = self._seed
        msg.map_name = self._map_name
        msg.num_agents = self._num_agents
        msg.load_factor = float(self._load_factor)
        msg.policy_tag = self._policy_tag
        msg.start_time = self.get_clock().now().to_msg()
        self._meta_pub.publish(msg)
        self.get_logger().info(
            f'[runner] run={self._run_id} RunMetadata published')

    # ══════════════════════════════════════════════════════════════════════════
    #  Subscriptions
    # ══════════════════════════════════════════════════════════════════════════

    def _on_map(self, msg: OccupancyGrid):
        with self._lock:
            first_map = self._map is None
            self._map = msg
            self._free_cells = [
                (idx % msg.info.width, idx // msg.info.width)
                for idx, v in enumerate(msg.data) if v == 0
            ]
        if first_map:
            self.get_logger().info(
                f'[runner] map {msg.info.width}×{msg.info.height}, '
                f'{len(self._free_cells)} free cells')

    def _on_agents_state(self, msg: AgentsStateArray):
        now = self.get_clock().now().nanoseconds * 1e-9
        to_release: List[str] = []

        with self._lock:
            for s in msg.states:
                aid = f'agent_{s.agent_id}'
                prev = self._agent_last_state.get(aid, -1)
                self._agent_last_state[aid] = s.state
                self._agent_poses[aid] = (s.pose.x, s.pose.y)

                # Detect completion: state transition OR proximity to goal
                completed_oid = None

                # Executing → Idle: order completed
                if prev == 1 and s.state == 0:
                    completed_oid = self._agent_order.get(aid)

                # Proximity-based completion: agent reached goal world position
                if completed_oid is None and aid in self._agent_order:
                    oid = self._agent_order[aid]
                    if oid in self._active_orders:
                        goal_wp = self._active_orders[oid].get('goal_wp')
                        if goal_wp:
                            dx = s.pose.x - goal_wp[0]
                            dy = s.pose.y - goal_wp[1]
                            dist = (dx * dx + dy * dy) ** 0.5
                            if dist < 1.0:  # within 1 m of goal
                                completed_oid = oid

                if completed_oid and completed_oid in self._active_orders:
                    info = self._active_orders.pop(completed_oid)
                    self._agent_order.pop(aid, None)
                    t_pl = info['t_planned']
                    t_sp = self._t_spawned.get(completed_oid, now)
                    dev = abs(now - t_pl)
                    cyc = now - t_sp
                    self._cycle_times.append(cyc)
                    self._schedule_deviations.append(dev)
                    self._completed += 1
                    self._in_flight.discard(completed_oid)
                    to_release.append(aid)
                    self.get_logger().info(
                        f'[runner] order={completed_oid} completed '
                        f'deviation={dev:.2f}s')
                    self._emit_event('completed', completed_oid, aid, now,
                                     {'deviation': round(dev, 3),
                                      'cycle': round(cyc, 3)})

        for aid in to_release:
            self._do_release(aid)

    # ══════════════════════════════════════════════════════════════════════════
    #  Order spawning
    # ══════════════════════════════════════════════════════════════════════════

    def _spawn_tick(self):
        if not self._spawning_active or self._run_finished:
            return
        if not self._order_queue:
            return

        order = self._order_queue.popleft()
        str_id = order['str_id']
        num_id = order['num_id']

        with self._lock:
            map_obj = self._map

        if map_obj is None:
            self._requeue(order)
            return

        info = map_obj.info
        res = info.resolution
        ox = info.origin.position.x
        oy = info.origin.position.y

        if self._use_router:
            with self._lock:
                agents = self._snapshot_agents()

            # Build Order message
            o = Order()
            o.order_id = num_id
            o.priority = 1
            for attr, (cx, cy) in [('pick', order['pick']), ('drop', order['drop'])]:
                ps = PoseStamped()
                ps.header.frame_id = 'map'
                ps.pose.position.x = ox + (cx + 0.5) * res
                ps.pose.position.y = oy + (cy + 0.5) * res
                setattr(o, attr, ps)

            # /allocate_tasks
            alloc_req = AllocateTasks.Request()
            alloc_req.agents = agents
            alloc_req.orders = [o]
            alloc_resp = self._call_svc(self._alloc_cli, alloc_req)

            if alloc_resp is None or not alloc_resp.success:
                reason = alloc_resp.message if alloc_resp else 'timeout'
                self.get_logger().warn(
                    f'[runner] allocate failed order={str_id}: {reason}')
                self._requeue(order)
                return

            agent_id: Optional[str] = None
            for i, oid_str in enumerate(alloc_resp.order_ids):
                if oid_str == str(num_id):
                    agent_id = alloc_resp.agent_ids[i]
                    break
            if agent_id is None and alloc_resp.agent_ids:
                agent_id = alloc_resp.agent_ids[0]

            if agent_id is None:
                self.get_logger().warn(
                    f'[runner] no agent for order={str_id}')
                self._requeue(order)
                return

            if not agent_id.startswith('agent_'):
                agent_id = f'agent_{agent_id}'

            with self._lock:
                already_busy = agent_id in self._agent_order
            if already_busy:
                self.get_logger().debug(
                    f'[runner] order={str_id} agent={agent_id} busy, requeueing')
                self._requeue(order)
                return

            with self._lock:
                pose = self._agent_poses.get(agent_id)
            if pose:
                start = (
                    max(0, int((pose[0] - ox) / res)),
                    max(0, int((pose[1] - oy) / res)),
                )
            else:
                start = order['pick']

            # /plan_paths
            sg = StartGoal()
            sg.agent_id = agent_id
            sg.start_cx, sg.start_cy = start
            sg.goal_cx, sg.goal_cy = order['drop']
            plan_req = PlanPaths.Request()
            plan_req.start_goals = [sg]
            plan_req.horizon_k = 30
            plan_resp = self._call_svc(self._plan_cli, plan_req)

            if plan_resp is None or not plan_resp.success:
                reason = plan_resp.message if plan_resp else 'timeout'
                self.get_logger().warn(
                    f'[runner] plan failed order={str_id}: {reason}, requeueing')
                self._requeue(order)
                return

            path_len = len(plan_resp.paths[0].cell_x) if plan_resp.paths else 0

        else:
            # Baseline: publish a straight-line path directly so ORCA node
            # (if active) and world_server have a path to follow.
            agent_id = self._allocate_greedy(order)
            if agent_id is None:
                self._requeue(order)
                return
            self._publish_straight_path(agent_id, order)
            path_len = 2

        t_planned = self.get_clock().now().nanoseconds * 1e-9
        goal_cx, goal_cy = order['drop']
        goal_wp = (ox + (goal_cx + 0.5) * res, oy + (goal_cy + 0.5) * res)

        with self._lock:
            self._active_orders[str_id] = {
                'agent_id': agent_id,
                't_planned': t_planned,
                'goal_wp': goal_wp,
            }
            self._agent_order[agent_id] = str_id
            self._in_flight.add(str_id)

        self.get_logger().info(
            f'[runner] order={str_id} agent={agent_id} '
            f'path_len={path_len} planned')
        self._emit_event('planned', str_id, agent_id, t_planned)

    def _allocate_greedy(self, order: dict) -> Optional[str]:
        """Pick the idle agent closest to order.pickup. Returns None if all busy."""
        pick_cx, pick_cy = order['pick']
        with self._lock:
            map_obj = self._map
            if map_obj is None:
                return None
            info = map_obj.info
            res = info.resolution
            ox = info.origin.position.x
            oy = info.origin.position.y
            candidates: Dict[str, Tuple[float, float]] = {}
            for i in range(self._num_agents):
                aid = f'agent_{i}'
                if aid in self._agent_order:
                    continue
                if self._agent_last_state.get(aid, 0) == 1:  # EXECUTING
                    continue
                candidates[aid] = self._agent_poses.get(aid, (0.0, 0.0))

        if not candidates:
            return None

        pick_wx = ox + (pick_cx + 0.5) * res
        pick_wy = oy + (pick_cy + 0.5) * res

        best_agent, best_dist = None, float('inf')
        for aid, (px, py) in candidates.items():
            d = ((px - pick_wx) ** 2 + (py - pick_wy) ** 2) ** 0.5
            if d < best_dist:
                best_dist, best_agent = d, aid
        return best_agent

    def _publish_straight_path(self, agent_id: str, order: dict):
        """Publish a two-pose nav_msgs/Path directly to the agent's path topic."""
        with self._lock:
            map_obj = self._map
            ax, ay = self._agent_poses.get(agent_id, (0.0, 0.0))
        if map_obj is None:
            return
        info = map_obj.info
        res = info.resolution
        ox = info.origin.position.x
        oy = info.origin.position.y
        drop_cx, drop_cy = order['drop']
        drop_wx = ox + (drop_cx + 0.5) * res
        drop_wy = oy + (drop_cy + 0.5) * res
        dx, dy = drop_wx - ax, drop_wy - ay
        dist = (dx * dx + dy * dy) ** 0.5
        travel_time = dist / 1.0  # max_speed = 1.0 m/s

        now_time = self.get_clock().now()
        now_stamp = now_time.to_msg()
        arrival_stamp = (
            now_time + Duration(nanoseconds=int(travel_time * 1e9))
        ).to_msg()

        p0 = PoseStamped()
        p0.header.frame_id = 'map'
        p0.header.stamp = now_stamp
        p0.pose.position.x = ax
        p0.pose.position.y = ay
        p0.pose.orientation.w = 1.0

        p1 = PoseStamped()
        p1.header.frame_id = 'map'
        p1.header.stamp = arrival_stamp
        p1.pose.position.x = drop_wx
        p1.pose.position.y = drop_wy
        p1.pose.orientation.w = 1.0

        path_msg = Path()
        path_msg.header.frame_id = 'map'
        path_msg.header.stamp = now_stamp
        path_msg.poses = [p0, p1]

        topic = f'/agents/{agent_id}/path'
        if topic not in self._path_pubs:
            self._path_pubs[topic] = self.create_publisher(Path, topic, 10)
        self._path_pubs[topic].publish(path_msg)
        self.get_logger().info(
            f'[runner] baseline path agent={agent_id} direct dist={dist:.1f}m')

    def _snapshot_agents(self) -> list:
        """Return current AgentState list. Caller must hold self._lock."""
        agents = []
        for i in range(self._num_agents):
            aid = f'agent_{i}'
            a = AgentStateMsg()
            a.agent_id = i
            # Report EXECUTING if runner already assigned an active order to
            # this agent, regardless of what WorldServer's state field says.
            # This prevents the allocator from double-assigning an agent.
            if aid in self._agent_order:
                a.state = 1  # EXECUTING
            else:
                a.state = self._agent_last_state.get(aid, 0)
            px, py = self._agent_poses.get(aid, (0.0, 0.0))
            a.pose.x = px
            a.pose.y = py
            agents.append(a)
        return agents

    def _requeue(self, order: dict):
        sid = order['str_id']
        tries = self._order_retry.get(sid, 0)
        if tries < 3:
            self._order_retry[sid] = tries + 1
            self._order_queue.append(order)
        else:
            self.get_logger().warn(
                f'[runner] order={sid} dropped after 3 retries')

    # ══════════════════════════════════════════════════════════════════════════
    #  Dynamic blocking
    # ══════════════════════════════════════════════════════════════════════════

    def _block_tick(self):
        with self._lock:
            if not self._free_cells:
                return
            idx = int(self._rng.integers(0, len(self._free_cells)))
            cx, cy = self._free_cells[idx]

        self.get_logger().info(
            f'[runner] blocking cell ({cx},{cy}) for {self._block_duration}s')

        def _pub(typ: int):
            m = MapChange()
            m.type = typ
            m.cell = GridCell(x=cx, y=cy)
            self._map_change_pub.publish(m)

        _pub(MapChange.BLOCKED)
        threading.Thread(target=_unblock_after,
                         args=(_pub, self._block_duration),
                         daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════════
    #  Service helpers
    # ══════════════════════════════════════════════════════════════════════════

    def _call_svc(self, client, request, timeout: float = 5.0):
        """Blocking async call; safe inside ReentrantCallbackGroup."""
        event = threading.Event()
        future = client.call_async(request)
        future.add_done_callback(lambda _: event.set())
        if not event.wait(timeout=timeout):
            self.get_logger().error(
                f'[runner] service timeout: {client.srv_name}')
            return None
        return future.result()

    def _do_release(self, agent_id: str):
        if not self._release_cli.service_is_ready():
            return
        req = ReservationRelease.Request()
        req.agent_id = agent_id
        self._release_cli.call_async(req)

    # ══════════════════════════════════════════════════════════════════════════
    #  KPI publication
    # ══════════════════════════════════════════════════════════════════════════

    def _publish_kpis(self):
        with self._lock:
            completed = self._completed
            cycles = list(self._cycle_times)
            devs = list(self._schedule_deviations)

        t_now = self.get_clock().now().nanoseconds * 1e-9
        elapsed_h = max((t_now - self._t_start) / 3600.0, 1e-9)

        msg = KPISummary()
        msg.run_id = self._run_id
        msg.throughput_orders_per_h = float(completed) / elapsed_h
        if cycles:
            msg.cycle_time_p50 = float(np.percentile(cycles, 50))
            msg.cycle_time_p95 = float(np.percentile(cycles, 95))
        if devs:
            msg.schedule_adherence_mean_s = float(np.mean(devs))
        self._kpi_pub.publish(msg)

    # ══════════════════════════════════════════════════════════════════════════
    #  Telemetry events
    # ══════════════════════════════════════════════════════════════════════════

    def _emit_event(self, kind: str, order_id: str, agent_id: str,
                    t: float, extra: dict = None):
        payload = {'type': kind, 'order_id': order_id,
                   'agent_id': agent_id, 't': t}
        if extra:
            payload.update(extra)
        msg = String()
        msg.data = json.dumps(payload)
        self._event_pub.publish(msg)

    # ══════════════════════════════════════════════════════════════════════════
    #  Run termination
    # ══════════════════════════════════════════════════════════════════════════

    def _end_run(self):
        if self._run_finished:
            return
        self._run_finished = True
        self._spawning_active = False
        self._end_timer.cancel()
        if self._block_timer:
            self._block_timer.cancel()
        self.get_logger().info(f'[runner] run={self._run_id} ending...')

        # Stop spawning
        if hasattr(self, '_spawn_timer') and self._spawn_timer:
            self._spawn_timer.cancel()

        # Drain in-flight orders — but hard cap at 20s regardless
        drain_deadline = time.monotonic() + 20.0
        while self._in_flight and time.monotonic() < drain_deadline:
            time.sleep(1.0)

        if self._in_flight:
            self.get_logger().warn(
                f'[runner] drain timeout — {len(self._in_flight)} orders incomplete')

        # Flush CSV regardless
        self._flush_csv()

        # Publish run_end
        msg = String()
        msg.data = self._run_id
        self._run_end_pub.publish(msg)
        self.get_logger().info(f'[runner] run={self._run_id} complete')

        time.sleep(2.0)
        rclpy.shutdown()
        os.kill(os.getpid(), signal.SIGTERM)

    def _flush_csv(self):
        with self._lock:
            completed = self._completed
            cycles = list(self._cycle_times)
            devs = list(self._schedule_deviations)

        t_now = self.get_clock().now().nanoseconds * 1e-9
        elapsed_h = max((t_now - self._t_start) / 3600.0, 1e-9)

        row = {
            'run_id': self._run_id,
            'seed': self._seed,
            'map_name': self._map_name,
            'num_agents': self._num_agents,
            'load_factor': float(self._load_factor),
            'policy_tag': self._policy_tag,
            'throughput': round(float(completed) / elapsed_h, 4),
            'cycle_p50': round(float(np.percentile(cycles, 50)), 4) if cycles else 0.0,
            'cycle_p95': round(float(np.percentile(cycles, 95)), 4) if cycles else 0.0,
            'ttc_p5': 0.0,
            'min_dist_p5': 0.0,
            'gridlock_count': 0,
            'schedule_adherence_mean': (
                round(float(np.mean(devs)), 4) if devs else 0.0),
            'utilization_pct': 0.0,
        }

        out_dir = os.path.join(self._output_dir, self._run_id)
        os.makedirs(out_dir, exist_ok=True)
        csv_path = os.path.join(out_dir, 'kpis.csv')
        write_header = not os.path.exists(csv_path)
        with open(csv_path, 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if write_header:
                w.writeheader()
            w.writerow(row)
        self.get_logger().info(f'[runner] KPIs → {csv_path}')


# ── Free-standing helper ───────────────────────────────────────────────────────

def _unblock_after(pub_fn, delay: float):
    time.sleep(delay)
    pub_fn(MapChange.UNBLOCKED)


# ── Entry point ───────────────────────────────────────────────────────────────

def main(args=None):
    rclpy.init(args=args)
    node = ScenarioRunner()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
