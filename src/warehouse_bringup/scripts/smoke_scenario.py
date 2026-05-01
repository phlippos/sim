#!/usr/bin/env python3
"""Smoke test: allocate 3 orders and plan paths for 3 agents.

Exit 0 on full success, exit 1 on any failure.
"""
import sys
import time

import rclpy
from rclpy.node import Node

from geometry_msgs.msg import Pose, Point, Quaternion
from warehouse_msgs.msg import AgentState, GridCell, Order, StartGoal
from warehouse_srvs.srv import AllocateTasks, PlanPaths


AGENTS = [
    {'id': 'agent_0', 'x': 0.5, 'y': 0.5},
    {'id': 'agent_1', 'x': 2.5, 'y': 0.5},
    {'id': 'agent_2', 'x': 4.5, 'y': 0.5},
]

ORDERS = [
    {'id': 'o0', 'pick': (1, 1), 'drop': (8, 1)},
    {'id': 'o1', 'pick': (3, 3), 'drop': (6, 3)},
    {'id': 'o2', 'pick': (5, 5), 'drop': (9, 5)},
]

# Start cells assumed for each agent (grid coords)
AGENT_STARTS = {
    'agent_0': (0, 0),
    'agent_1': (2, 0),
    'agent_2': (4, 0),
}


def _call(node, client, request, timeout=10.0):
    future = client.call_async(request)
    start = time.time()
    while not future.done():
        rclpy.spin_once(node, timeout_sec=0.1)
        if time.time() - start > timeout:
            return None
    return future.result()


def main():
    rclpy.init()
    node = Node('smoke_scenario')

    alloc_client = node.create_client(AllocateTasks, '/allocate_tasks')
    plan_client = node.create_client(PlanPaths, '/plan_paths')

    print('[smoke] Waiting for /allocate_tasks ...')
    if not alloc_client.wait_for_service(timeout_sec=10.0):
        print('[smoke] ERROR: /allocate_tasks not available')
        sys.exit(1)

    print('[smoke] Waiting for /plan_paths ...')
    if not plan_client.wait_for_service(timeout_sec=10.0):
        print('[smoke] ERROR: /plan_paths not available')
        sys.exit(1)

    # Build AllocateTasks request
    alloc_req = AllocateTasks.Request()
    for a in AGENTS:
        ag = AgentState()
        ag.agent_id = a['id']
        pose = Pose()
        pose.position = Point(x=a['x'], y=a['y'], z=0.0)
        pose.orientation = Quaternion(w=1.0)
        ag.pose = pose
        alloc_req.agents.append(ag)

    for o in ORDERS:
        order = Order()
        order.order_id = o['id']
        pick = GridCell()
        pick.x, pick.y = o['pick']
        order.pick = pick
        drop = GridCell()
        drop.x, drop.y = o['drop']
        order.drop = drop
        alloc_req.orders.append(order)

    alloc_resp = _call(node, alloc_client, alloc_req)
    if alloc_resp is None or not alloc_resp.success:
        msg = getattr(alloc_resp, 'message', 'timeout') if alloc_resp else 'timeout'
        print(f'[smoke] ERROR: allocation failed: {msg}')
        sys.exit(1)

    assignment = dict(zip(alloc_resp.order_ids, alloc_resp.agent_ids))
    for oid, aid in assignment.items():
        print(f'[smoke] order {oid} → {aid}  ✓')

    # Build PlanPaths request
    plan_req = PlanPaths.Request()
    plan_req.horizon_k = 30

    for oid, aid in assignment.items():
        order = next(o for o in ORDERS if o['id'] == oid)
        sg = StartGoal()
        sg.agent_id = aid
        sx, sy = AGENT_STARTS.get(aid, (0, 0))
        sg.start_cx = sx
        sg.start_cy = sy
        sg.goal_cx, sg.goal_cy = order['pick']
        plan_req.start_goals.append(sg)

    plan_resp = _call(node, plan_client, plan_req)
    if plan_resp is None:
        print('[smoke] ERROR: /plan_paths timed out')
        sys.exit(1)

    n_planned = len(plan_resp.paths)
    n_total = len(plan_req.start_goals)
    print(f'[smoke] paths planned: {n_planned}/{n_total}  '
          + ('✓' if n_planned == n_total else '✗'))

    if plan_resp.success:
        print('[smoke] all success')
        sys.exit(0)
    else:
        print(f'[smoke] PARTIAL: {plan_resp.message}')
        sys.exit(1)


if __name__ == '__main__':
    main()
