from collections import deque
import threading
import time

from nav_msgs.msg import OccupancyGrid, Path
import rclpy
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy

from warehouse_msgs.msg import CellSequence, GridCell, PlannedPath, RouterDiagnostic
from warehouse_srvs.srv import (
    PlanPaths,
    ReservationCanReserve,
    ReservationCommit,
)

from .heuristic import ManhattanHeuristic
from .path_time_stamper import PathTimeStamper
from .whca_star_planner import WHCAStarPlanner


class RouterNode(Node):

    def __init__(self):
        super().__init__('router_node')

        self.declare_parameter('horizon_k', 30)
        self.declare_parameter('dt', 0.5)
        self.declare_parameter('max_retries', 3)
        self.declare_parameter('planner_strategy', 'whca')

        horizon_k = self.get_parameter('horizon_k').value
        dt = self.get_parameter('dt').value
        max_retries = self.get_parameter('max_retries').value

        self._dt = dt
        self._planner = WHCAStarPlanner(horizon_k=horizon_k,
                                        max_retries=max_retries)
        self._heuristic = ManhattanHeuristic()

        self._map: OccupancyGrid | None = None
        self._latencies: deque = deque(maxlen=20)
        self._cb_group = ReentrantCallbackGroup()

        map_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )
        self._map_sub = self.create_subscription(
            OccupancyGrid, '/map', self._on_map, map_qos)

        self._can_reserve_client = self.create_client(
            ReservationCanReserve, '/reservation/can_reserve',
            callback_group=self._cb_group)
        self._commit_client = self.create_client(
            ReservationCommit, '/reservation/commit',
            callback_group=self._cb_group)

        self._plan_srv = self.create_service(
            PlanPaths, '/plan_paths', self._handle_plan_paths,
            callback_group=self._cb_group)

        self._diag_pub = self.create_publisher(RouterDiagnostic,
                                               '/router/diagnostics', 10)
        self.create_timer(1.0, self._publish_diagnostics)

        self._path_publishers: dict = {}
        self._path_pub_lock = threading.Lock()

        self.get_logger().info('RouterNode ready.')

    # ------------------------------------------------------------------
    # Map
    # ------------------------------------------------------------------

    def _on_map(self, msg: OccupancyGrid):
        self._map = msg
        self.get_logger().info(
            f'Map received: {msg.info.width}x{msg.info.height}')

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
        rclpy.shutdown()
