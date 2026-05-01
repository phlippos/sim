import rclpy
from rclpy.node import Node

from warehouse_srvs.srv import AllocateTasks

from WarehouseAllocator.CostFunction import CostFunction
from WarehouseAllocator.GreedyAssignment import GreedyAssignment
from WarehouseAllocator.HungarianAssignment import HungarianAssignment


class AllocatorNode(Node):

    def __init__(self):
        super().__init__('allocator_node')

        self.declare_parameter('strategy', 'greedy')
        self.declare_parameter('repair_interval_s', 5.0)
        self.declare_parameter('w_distance', 1.0)
        self.declare_parameter('w_queue_delay', 0.5)
        self.declare_parameter('w_lateness', 0.8)
        self.declare_parameter('w_battery', 0.3)

        self._last_greedy_result = None
        self._last_agents = None
        self._last_orders = None

        self._srv = self.create_service(
            AllocateTasks,
            '/allocate_tasks',
            self._handle_allocate,
        )

        repair_interval = self.get_parameter('repair_interval_s').value
        self._repair_timer = self.create_timer(repair_interval, self._repair_callback)

        self.get_logger().info('AllocatorNode ready.')

    def _build_cost_fn(self) -> CostFunction:
        return CostFunction(
            w_distance=self.get_parameter('w_distance').value,
            w_queue_delay=self.get_parameter('w_queue_delay').value,
            w_lateness=self.get_parameter('w_lateness').value,
            w_battery=self.get_parameter('w_battery').value,
        )

    def _select_strategy(self, name: str):
        if name == 'hungarian':
            return HungarianAssignment()
        return GreedyAssignment()

    def _handle_allocate(self, request, response):
        try:
            cost_fn = self._build_cost_fn()
            strategy_name = self.get_parameter('strategy').value
            strategy = self._select_strategy(strategy_name)

            assignment = strategy.assign(request.agents, request.orders, cost_fn)

            for order_id, agent_id in assignment.items():
                response.order_ids.append(str(order_id))
                response.agent_ids.append(str(agent_id))

            if strategy_name == 'greedy':
                self._last_greedy_result = assignment
                self._last_agents = list(request.agents)
                self._last_orders = list(request.orders)

            response.success = True
            self.get_logger().info(
                f'Allocated {len(assignment)} order(s) via {strategy_name}.'
            )
        except Exception as exc:
            response.success = False
            response.message = str(exc)
            self.get_logger().error(f'Allocation failed: {exc}')

        return response

    def _repair_callback(self):
        strategy_name = self.get_parameter('strategy').value
        if strategy_name != 'hungarian':
            return
        if self._last_greedy_result is None:
            return

        cost_fn = self._build_cost_fn()
        hungarian = HungarianAssignment()
        new_result = hungarian.assign(
            self._last_agents, self._last_orders, cost_fn
        )

        if new_result != self._last_greedy_result:
            self.get_logger().info(
                f'[repair] Hungarian differs from greedy cache. '
                f'greedy={self._last_greedy_result} hungarian={new_result}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = AllocatorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
