import os

from builtin_interfaces.msg import Duration
from nav_msgs.msg import OccupancyGrid
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from visualization_msgs.msg import Marker, MarkerArray

from warehouse_srvs.srv import (
    QueryReservationSlot,
    ReservationCanReserve,
    ReservationCommit,
    ReservationRelease,
)

from .corridor_detector import CorridorDetector
from .reservation_table import ReservationTable
from .token_manager import TokenManager


class ReservationNode(Node):

    def __init__(self):
        super().__init__('reservation_node')

        self.declare_parameter('horizon_k', 30)
        self.declare_parameter('ring_buffer_size', 256)
        self.declare_parameter('fairness_cap', 3)
        self.declare_parameter('debug_mode', False)

        horizon_k = self.get_parameter('horizon_k').value
        ring_buffer_size = self.get_parameter('ring_buffer_size').value
        fairness_cap = self.get_parameter('fairness_cap').value
        debug_mode = self.get_parameter('debug_mode').value

        if debug_mode:
            os.environ['RESERVATION_DEBUG'] = '1'

        self._table = ReservationTable(horizon_k, ring_buffer_size)
        self._token_mgr = TokenManager(fairness_cap=fairness_cap)
        self._corridors: dict = {}
        self._map_info = None
        self._map_received = False

        map_qos = QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )
        self._map_sub = self.create_subscription(
            OccupancyGrid, '/map', self._on_map, map_qos)

        self._srv_can_reserve = self.create_service(
            ReservationCanReserve,
            '/reservation/can_reserve',
            self._handle_can_reserve,
        )
        self._srv_commit = self.create_service(
            ReservationCommit,
            '/reservation/commit',
            self._handle_commit,
        )
        self._srv_release = self.create_service(
            ReservationRelease,
            '/reservation/release',
            self._handle_release,
        )
        self._srv_query = self.create_service(
            QueryReservationSlot,
            '/reservation/query_slot',
            self._handle_query,
        )

        self._marker_pub = self.create_publisher(
            MarkerArray, '/markers/reservations', 10)
        self._token_marker_pub = self.create_publisher(
            MarkerArray, '/markers/corridor_tokens', 10)

        self.create_timer(1.0, self._publish_markers)

        self.get_logger().info('ReservationNode started')

    # ------------------------------------------------------------------
    # Map callback
    # ------------------------------------------------------------------

    def _on_map(self, msg: OccupancyGrid):
        self._map_info = msg.info
        detector = CorridorDetector(msg)
        self._corridors = detector.detect()
        if not self._map_received:
            self._map_received = True
            self.get_logger().info(
                f'Map received ({msg.info.width}x{msg.info.height}); '
                f'detected {len(self._corridors)} corridors')

    # ------------------------------------------------------------------
    # Service handlers
    # ------------------------------------------------------------------

    def _handle_can_reserve(self, request, response):
        cells = list(request.cells.cells)
        ok, conflicts = self._table.can_reserve(
            request.agent_id, cells, int(request.t_start))
        response.can_reserve = ok
        response.conflicts = conflicts
        return response

    def _handle_commit(self, request, response):
        cells = list(request.cells.cells)
        committed = self._table.commit(
            request.agent_id, cells, int(request.t_start))
        response.committed = committed
        response.message = 'ok' if committed else 'conflict detected during commit'
        return response

    def _handle_release(self, request, response):
        response.released = self._table.release(request.agent_id)
        return response

    def _handle_query(self, request, response):
        owner = self._table.query(request.cell, int(request.time_slot))
        response.occupied = owner is not None
        response.owner_agent_id = owner if owner is not None else ''
        return response

    # ------------------------------------------------------------------
    # Marker publisher
    # ------------------------------------------------------------------

    def _publish_markers(self):
        now = self.get_clock().now().to_msg()
        lifetime = Duration(sec=2, nanosec=0)

        reservation_array = MarkerArray()
        token_array = MarkerArray()

        if self._map_info is not None:
            res = self._map_info.resolution
            ox = self._map_info.origin.position.x
            oy = self._map_info.origin.position.y

            for mid, (key, _agent) in enumerate(self._table.slots.items()):
                x, y, _slot_mod = key
                m = Marker()
                m.header.frame_id = 'map'
                m.header.stamp = now
                m.ns = 'reservations'
                m.id = mid
                m.type = Marker.CUBE
                m.action = Marker.ADD
                m.pose.position.x = ox + (x + 0.5) * res
                m.pose.position.y = oy + (y + 0.5) * res
                m.pose.position.z = 0.1
                m.pose.orientation.w = 1.0
                m.scale.x = res * 0.8
                m.scale.y = res * 0.8
                m.scale.z = 0.1
                m.color.r = 1.0
                m.color.g = 0.5
                m.color.b = 0.0
                m.color.a = 0.5
                m.lifetime = lifetime
                reservation_array.markers.append(m)

            for mid, (corridor_id, cells) in enumerate(self._corridors.items()):
                if not cells:
                    continue
                cx = sum(c.x for c in cells) / len(cells)
                cy = sum(c.y for c in cells) / len(cells)
                holder = self._token_mgr._holders.get(corridor_id)

                m = Marker()
                m.header.frame_id = 'map'
                m.header.stamp = now
                m.ns = 'corridor_tokens'
                m.id = mid
                m.type = Marker.ARROW
                m.action = Marker.ADD
                m.pose.position.x = ox + (cx + 0.5) * res
                m.pose.position.y = oy + (cy + 0.5) * res
                m.pose.position.z = 0.5
                m.pose.orientation.w = 1.0
                m.scale.x = res
                m.scale.y = res * 0.2
                m.scale.z = res * 0.2
                if holder is not None:
                    m.color.r = 0.0
                    m.color.g = 1.0
                    m.color.b = 0.0
                else:
                    m.color.r = 0.5
                    m.color.g = 0.5
                    m.color.b = 0.5
                m.color.a = 0.8
                m.lifetime = lifetime
                token_array.markers.append(m)

        self._marker_pub.publish(reservation_array)
        self._token_marker_pub.publish(token_array)


def main(args=None):
    rclpy.init(args=args)
    node = ReservationNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass
