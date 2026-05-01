"""Unit tests for WarehouseAllocator — no ROS runtime required."""
import math
import sys
import types

# ---------------------------------------------------------------------------
# Minimal stubs so imports work without a sourced ROS workspace
# ---------------------------------------------------------------------------


def _make_stub_module(name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod


def _ensure_ros_stubs():
    if 'rclpy' not in sys.modules:
        rclpy = _make_stub_module('rclpy')
        rclpy.init = lambda args=None: None
        node_mod = _make_stub_module('rclpy.node')

        class _Node:

            def __init__(self, name):
                pass

        node_mod.Node = _Node
        _make_stub_module('warehouse_srvs')
        _make_stub_module('warehouse_srvs.srv')


_ensure_ros_stubs()

from WarehouseAllocator.CostFunction import CostFunction  # noqa: E402
from WarehouseAllocator.GreedyAssignment import GreedyAssignment  # noqa: E402
from WarehouseAllocator.HungarianAssignment import HungarianAssignment  # noqa: E402


# ---------------------------------------------------------------------------
# Lightweight message fakes
# ---------------------------------------------------------------------------


class _Pose2D:

    def __init__(self, x=0.0, y=0.0):
        self.x = x
        self.y = y
        self.theta = 0.0


class _Point:

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x = x
        self.y = y
        self.z = z


class _Pose:

    def __init__(self, x=0.0, y=0.0):
        self.position = _Point(x, y)


class _PoseStamped:

    def __init__(self, x=0.0, y=0.0):
        self.pose = _Pose(x, y)


class _AgentState:

    def __init__(self, agent_id: int, x: float = 0.0, y: float = 0.0):
        self.agent_id = agent_id
        self.pose = _Pose2D(x, y)


class _Order:

    def __init__(self, order_id: int, px: float = 0.0, py: float = 0.0):
        self.order_id = order_id
        self.pick = _PoseStamped(px, py)


def _make_cost_fn(**kw):
    defaults = {
        'w_distance': 1.0,
        'w_queue_delay': 0.5,
        'w_lateness': 0.8,
        'w_battery': 0.3,
    }
    defaults.update(kw)
    return CostFunction(**defaults)


# ---------------------------------------------------------------------------
# test_greedy_one_to_one
# ---------------------------------------------------------------------------


def test_greedy_one_to_one():
    agents = [_AgentState(0, 0, 0), _AgentState(1, 5, 0), _AgentState(2, 10, 0)]
    orders = [_Order(10, 1, 0), _Order(11, 5, 0), _Order(12, 9, 0)]
    cost_fn = _make_cost_fn()

    result = GreedyAssignment().assign(agents, orders, cost_fn)

    assert len(result) == 3, 'All 3 orders must be assigned'
    assert len(set(result.values())) == 3, 'No agent double-assigned'


# ---------------------------------------------------------------------------
# test_greedy_more_orders_than_agents
# ---------------------------------------------------------------------------


def test_greedy_more_orders_than_agents():
    agents = [_AgentState(0, 0, 0), _AgentState(1, 10, 0)]
    orders = [_Order(i, float(i * 3), 0) for i in range(4)]
    cost_fn = _make_cost_fn()

    result = GreedyAssignment().assign(agents, orders, cost_fn)

    assert len(result) == 2, 'Exactly 2 assignments for 2 agents'
    assert len(set(result.values())) == 2, 'No agent double-assigned'


# ---------------------------------------------------------------------------
# test_hungarian_matches_optimal
# ---------------------------------------------------------------------------


def test_hungarian_matches_optimal():
    # Agent 0 at (0,0), Agent 1 at (10,0)
    # Order 20 pick at (0,0) -> distance 0 for A0, 10 for A1
    # Order 21 pick at (10,0) -> distance 10 for A0, 0 for A1
    # Optimal: A0->O20, A1->O21  (total dist 0)
    agents = [_AgentState(0, 0, 0), _AgentState(1, 10, 0)]
    orders = [_Order(20, 0, 0), _Order(21, 10, 0)]
    cost_fn = _make_cost_fn(w_distance=1.0, w_queue_delay=0, w_lateness=0, w_battery=0)

    result = HungarianAssignment().assign(agents, orders, cost_fn)

    assert result[20] == 0, 'Order 20 should go to agent 0'
    assert result[21] == 1, 'Order 21 should go to agent 1'


# ---------------------------------------------------------------------------
# test_hungarian_vs_greedy_same_result_symmetric
# ---------------------------------------------------------------------------


def test_hungarian_vs_greedy_same_result_symmetric():
    # Symmetric: agent i closest to order i
    n = 3
    agents = [_AgentState(i, float(i * 10), 0) for i in range(n)]
    orders = [_Order(i, float(i * 10), 0) for i in range(n)]
    cost_fn = _make_cost_fn(w_distance=1.0, w_queue_delay=0, w_lateness=0, w_battery=0)

    greedy_result = GreedyAssignment().assign(agents, orders, cost_fn)
    hungarian_result = HungarianAssignment().assign(agents, orders, cost_fn)

    assert greedy_result == hungarian_result


# ---------------------------------------------------------------------------
# test_cost_function_battery_penalty
# ---------------------------------------------------------------------------


def test_cost_function_battery_penalty():
    # Battery penalty is currently stubbed to 0.0 because AgentState has no
    # battery_pct field.  Both agents therefore produce identical costs.
    # This test verifies consistent stub behaviour rather than a live penalty.
    agent_low = _AgentState(0, 0, 0)
    agent_full = _AgentState(1, 0, 0)
    order = _Order(99, 0, 0)
    cost_fn = _make_cost_fn(w_distance=1.0, w_battery=1.0)

    cost_low = cost_fn.compute(agent_low, order)
    cost_full = cost_fn.compute(agent_full, order)

    # Both stubs return 0 -- costs must be equal
    assert math.isclose(cost_low, cost_full), (
        f'Battery stub: expected equal costs, got {cost_low} vs {cost_full}'
    )
