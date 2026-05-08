import json
import threading
import time
from collections import deque

from nav_msgs.msg import OccupancyGrid, Path
import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String

from warehouse_msgs.msg import (
    AgentsStateArray,
    CellSequence,
    GridCell,
    MapChange,
    PlannedPath,
    RouterDiagnostic,
)
from warehouse_srvs.srv import (
    PlanPaths,
    ReservationCanReserve,
    ReservationCommit,
    ReservationRelease,
)

from .heuristic import ManhattanHeuristic
from .path_time_stamper import PathTimeStamper
from .replan_manager import ReplanManager
from .whca_star_planner import WHCAStarPlanner


class RouterNode(Node):

    def __init__(self):
        super().__init__('router_node')

        self.declare_parameter('horizon_k', 30)
        self.declare_parameter('dt', 0.5)
        self.declare_parameter('max_retries', 3)
        self.declare_parameter('planner_strategy', 'whca')
        self.declare_parameter('path_republish_hz', 1.0)
        self.declare_parameter('replan_burst_limit', 3)
        self.declare_parameter('replan_window_s', 5.0)
        self.declare_parameter('replan_cooldown_s', 10.0)

        horizon_k = self.get_parameter('horizon_k').value
        dt = self.get_parameter('dt').value
        max_retries = self.get_parameter('max_retries').value
        path_republish_hz = self.get_parameter('path_republish_hz').value
        replan_burst_limit = self.get_parameter('replan_burst_limit').value
        replan_window_s = self.get_parameter('replan_window_s').value
        replan_cooldown_s = self.get_parameter('replan_cooldown_s').value

        self._dt = dt
        self._horizon_k = horizon_k
        self._planner = WHCAStarPlanner(horizon_k=horizon_k,
                                        max_retries=max_retries)
        self._heuristic = ManhattanHeuristic()

        self._map: OccupancyGrid | None = None
        self._map_received = False
        self._latencies: deque = deque(maxlen=20)
        self._cb_group = ReentrantCallbackGroup()

        # Path state — nav_paths for heartbeat, cell_paths for intersection check
        self._active_nav_paths: dict[str, Path] = {}
        self._active_cell_paths: dict[str, list] = {}
        self._path_state_lock = threading.Lock()

        # Agent tracking (updated from /world/agents_state)
        self._agent_poses: dict[str, tuple] = {}   # agent_id → (world_x, world_y)
        self._agent_goals: dict[str, tuple] = {}   # agent_id → (goal_cx, goal_cy)
        self._agent_lock = threading.Lock()

        map_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )
        self._map_sub = self.create_subscription(
            OccupancyGrid, '/map', self._on_map, map_qos)
        self._state_sub = self.create_subscription(
            AgentsStateArray, '/world/agents_state',
            self._on_agents_state, 10, callback_group=self._cb_group)
        self._order_event_sub = self.create_subscription(
            String, '/telemetry/order_event',
            self._on_order_event, 10, callback_group=self._cb_group)

        self._can_reserve_client = self.create_client(
            ReservationCanReserve, '/reservation/can_reserve',
            callback_group=self._cb_group)
        self._commit_client = self.create_client(
            ReservationCommit, '/reservation/commit',
            callback_group=self._cb_group)
        self._release_client = self.create_client(
            ReservationRelease, '/reservation/release',
            callback_group=self._cb_group)

        self._plan_srv = self.create_service(
            PlanPaths, '/plan_paths', self._handle_plan_paths,
            callback_group=self._cb_group)

        self._diag_pub = self.create_publisher(RouterDiagnostic,
                                               '/router/diagnostics', 10)
        self.create_timer(1.0, self._publish_diagnostics)

        # Path republish heartbeat at path_republish_hz (default 1 Hz)
        heartbeat_period = 1.0 / max(path_republish_hz, 0.1)
        self.create_timer(heartbeat_period, self._republish_active_paths,
                          callback_group=self._cb_group)

        self._path_publishers: dict = {}
        self._path_pub_lock = threading.Lock()

        # ReplanManager wired after all state is initialised
        self._replan_manager = ReplanManager(
            replan_fn=self._do_replan,
            release_fn=self._do_release,
            active_cell_paths=self._active_cell_paths,
            agent_poses=self._agent_poses,
            agent_goals=self._agent_goals,
            logger=self.get_logger(),
            burst_limit=replan_burst_limit,
            window_s=replan_window_s,
            cooldown_s=replan_cooldown_s,
        )
        self.create_subscription(
            MapChange, '/world/map_changes',
            self._replan_manager.on_map_change, 10,
            callback_group=self._cb_group)

        self.get_logger().info('RouterNode ready.')

    # ------------------------------------------------------------------
    # Map
    # ------------------------------------------------------------------

    def _on_map(self, msg: OccupancyGrid):
        self._map = msg
        if not self._map_received:
            self._map_received = True
            self.get_logger().info(
                f'Map received: {msg.info.width}x{msg.info.height}')

    # ------------------------------------------------------------------
    # Agent state snapshot
    # ------------------------------------------------------------------

    def _on_agents_state(self, msg: AgentsStateArray):
        with self._agent_lock:
            for s in msg.states:
                aid = f'agent_{s.agent_id}'
                self._agent_poses[aid] = (s.pose.x, s.pose.y)

    def _on_order_event(self, msg: String):
        try:
            payload = json.loads(msg.data)
        except json.JSONDecodeError:
            return
        if payload.get('type') == 'completed':
            agent_id = payload.get('agent_id', '')
            if not agent_id.startswith('agent_'):
                agent_id = f'agent_{agent_id}'
            with self._path_state_lock:
                self._active_nav_paths.pop(agent_id, None)
                self._active_cell_paths.pop(agent_id, None)
            with self._agent_lock:
                self._agent_goals.pop(agent_id, None)

    # ------------------------------------------------------------------
    # Path heartbeat (1 Hz by default)
    # ------------------------------------------------------------------

    def _republish_active_paths(self):
        with self._path_state_lock:
            items = list(self._active_nav_paths.items())
        now_msg = self.get_clock().now().to_msg()
        for agent_id, path in items:
            path.header.stamp = now_msg
            self._publish_agent_path(agent_id, path)

    # ------------------------------------------------------------------
    # Service: /plan_paths
    # ------------------------------------------------------------------

    def _handle_plan_paths(self, request, response):
        t_begin = time.monotonic()

        if self._map is None:
            self.get_logger().error('[router] No map received yet.')
            response.success = False
            response.message = 'no map'
            return response

        start_goals = list(request.start_goals)

        def slack(sg):
            return abs(sg.start_cx - sg.goal_cx) + abs(sg.start_cy - sg.goal_cy)

        start_goals.sort(key=lambda sg: slack(sg))

        t0_ros = self.get_clock().now().to_msg()
        t0_slot = 0
        failed = 0
        reservation_fn = self._make_reservation_fn()

        for sg in start_goals:
            agent_id = sg.agent_id
            start = GridCell(x=sg.start_cx, y=sg.start_cy)
            goal = GridCell(x=sg.goal_cx, y=sg.goal_cy)

            priority = 1.0 / (slack(sg) + 1)
            plan = self._planner.plan(
                agent_id, start, goal, t0_slot,
                self._map, reservation_fn,
                self._heuristic, priority)

            if plan is None:
                self.get_logger().warn(
                    f'[router] agent={agent_id} planning failed after retries.')
                failed += 1
                continue

            self._commit_path(agent_id, plan, t0_slot)

            nav_path = PathTimeStamper.stamp(
                agent_id, plan, t0_ros, self._dt, self._map.info)

            with self._path_state_lock:
                self._active_nav_paths[agent_id] = nav_path
                self._active_cell_paths[agent_id] = list(plan)

            with self._agent_lock:
                self._agent_goals[agent_id] = (sg.goal_cx, sg.goal_cy)

            self._publish_agent_path(agent_id, nav_path)

            pp = PlannedPath()
            pp.agent_id = agent_id
            pp.cell_x = [c.x for c in plan]
            pp.cell_y = [c.y for c in plan]
            pp.timestamps = [t0_ros.sec + i * self._dt for i in range(len(plan))]
            pp.success = True
            response.paths.append(pp)

        response.success = (failed == 0)
        response.message = 'ok' if failed == 0 else f'partial: {failed} agents failed'

        elapsed_ms = (time.monotonic() - t_begin) * 1000.0
        self._latencies.append(elapsed_ms)
        return response

    # ------------------------------------------------------------------
    # Replan (called by ReplanManager)
    # ------------------------------------------------------------------

    def _do_replan(self, agent_id: str) -> bool:
        """Plan a fresh path for agent_id using last-known pose and stored goal."""
        with self._agent_lock:
            pose = self._agent_poses.get(agent_id)
            goal_cell = self._agent_goals.get(agent_id)

        if pose is None or goal_cell is None:
            self.get_logger().warn(
                f'[router] _do_replan: no pose/goal for {agent_id}')
            return False

        if self._map is None:
            return False

        info = self._map.info
        res = info.resolution
        ox = info.origin.position.x
        oy = info.origin.position.y
        start_cx = max(0, int((pose[0] - ox) / res))
        start_cy = max(0, int((pose[1] - oy) / res))

        start = GridCell(x=start_cx, y=start_cy)
        goal = GridCell(x=goal_cell[0], y=goal_cell[1])

        t0_ros = self.get_clock().now().to_msg()
        reservation_fn = self._make_reservation_fn()

        plan = self._planner.plan(
            agent_id, start, goal, 0,
            self._map, reservation_fn,
            self._heuristic, 1.0)

        if plan is None:
            return False

        self._commit_path(agent_id, plan, 0)
        nav_path = PathTimeStamper.stamp(
            agent_id, plan, t0_ros, self._dt, self._map.info)

        with self._path_state_lock:
            self._active_nav_paths[agent_id] = nav_path
            self._active_cell_paths[agent_id] = list(plan)

        self._publish_agent_path(agent_id, nav_path)
        return True

    def _do_release(self, agent_id: str) -> None:
        """Fire-and-forget reservation release."""
        if not self._release_client.service_is_ready():
            return
        req = ReservationRelease.Request()
        req.agent_id = agent_id
        self._release_client.call_async(req)

    # ------------------------------------------------------------------
    # Reservation helpers
    # ------------------------------------------------------------------

    def _make_reservation_fn(self):
        def reservation_fn(agent_id, cells, t_start):
            req = ReservationCanReserve.Request()
            req.agent_id = agent_id
            seq = CellSequence()
            seq.cells = list(cells)
            req.cells = seq
            req.t_start = t_start
            resp = self._call_service(self._can_reserve_client, req)
            if resp is None:
                return True, []
            return resp.can_reserve, resp.conflicts
        return reservation_fn

    def _commit_path(self, agent_id: str, cells: list, t_start: int):
        req = ReservationCommit.Request()
        req.agent_id = agent_id
        seq = CellSequence()
        seq.cells = list(cells)
        req.cells = seq
        req.t_start = t_start
        resp = self._call_service(self._commit_client, req)
        if resp is None or not resp.committed:
            self.get_logger().warn(
                f'[router] commit failed for agent={agent_id}')

    def _call_service(self, client, request, timeout: float = 5.0):
        """Blocking service call safe to use inside a ReentrantCallbackGroup."""
        event = threading.Event()
        future = client.call_async(request)
        future.add_done_callback(lambda _: event.set())
        if not event.wait(timeout=timeout):
            self.get_logger().error(
                f'[router] service call timed out: {client.srv_name}')
            return None
        return future.result()

    # ------------------------------------------------------------------
    # Path publisher
    # ------------------------------------------------------------------

    def _publish_agent_path(self, agent_id: str, path: Path):
        with self._path_pub_lock:
            if agent_id not in self._path_publishers:
                qos = QoSProfile(
                    depth=1,
                    reliability=ReliabilityPolicy.RELIABLE,
                    durability=DurabilityPolicy.TRANSIENT_LOCAL,
                )
                self._path_publishers[agent_id] = self.create_publisher(
                    Path, f'/agents/{agent_id}/path', qos)
        self._path_publishers[agent_id].publish(path)

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def _publish_diagnostics(self):
        msg = RouterDiagnostic()
        msg.call_count = len(self._latencies)
        if self._latencies:
            sorted_lats = sorted(self._latencies)
            n = len(sorted_lats)
            msg.p50_latency_ms = sorted_lats[int(0.50 * n)]
            msg.p95_latency_ms = sorted_lats[min(int(0.95 * n), n - 1)]
        self._diag_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = RouterNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass
