"""
Phase F bringup — launches all warehouse simulation nodes in dependency order
with configurable delays between groups.

Groups:
  1 (0 s)  : world_server, reservation_node
  2 (+2 s) : allocator_node, router_node
  3 (+4 s) : orca_node × N, deadlock_detector
  4 (+5 s) : scenario_runner, kpi_accumulator
  Optional : rviz2 (use_rviz=true), rosbag (record_bag=true)
"""

import os
import subprocess

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    LogInfo,
    OpaqueFunction,
    Shutdown,
    TimerAction,
)
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context, *args, **kwargs):
    pkg_bringup = get_package_share_directory('warehouse_bringup')
    pkg_allocator = get_package_share_directory('WarehouseAllocator')
    pkg_router = get_package_share_directory('WarehouseRouter')

    # ── Resolve launch arguments ───────────────────────────────────────────────
    num_agents = int(LaunchConfiguration('num_agents').perform(context))
    seed = LaunchConfiguration('seed').perform(context)
    policy_tag = LaunchConfiguration('policy_tag').perform(context)
    control_mode = LaunchConfiguration('control_mode').perform(context)
    use_rviz = LaunchConfiguration('use_rviz').perform(context)
    record_bag = LaunchConfiguration('record_bag').perform(context)
    output_dir = LaunchConfiguration('output_dir').perform(context)
    run_duration_s = LaunchConfiguration('run_duration_s').perform(context)
    scenario_file = LaunchConfiguration('scenario_file').perform(context)
    map_name = LaunchConfiguration('map_name').perform(context)
    num_orders = int(LaunchConfiguration('num_orders').perform(context))
    order_spawn_interval_s = float(
        LaunchConfiguration('order_spawn_interval_s').perform(context))

    # Locate scenarios directory relative to this launch file's install location.
    # The scenarios/ folder lives at <ws_root>/scenarios/ which is two levels up
    # from install/warehouse_bringup/ (install → ws_root → ... we search).
    if not scenario_file:
        ws_root = _find_ws_root(pkg_bringup)
        candidate = os.path.join(
            ws_root, 'scenarios', 'A_high_S1_ORCA_seed1024.yaml')
        if os.path.exists(candidate):
            scenario_file = candidate

    run_id = f'{policy_tag}_{map_name}_s{seed}'

    # ── Config files ───────────────────────────────────────────────────────────
    scenario_cfg = os.path.join(pkg_bringup, 'config', 'scenario.yaml')
    allocator_cfg = os.path.join(pkg_allocator, 'config', 'allocator.yaml')
    router_cfg = os.path.join(pkg_router, 'config', 'router.yaml')

    # ── Group 1 — core sim (no delay) ─────────────────────────────────────────
    world_params: list = []
    if scenario_file:
        world_params = [{'scenario_file': scenario_file}]

    world_server = Node(
        package='WorldServer',
        executable='bringup',
        name='world_server',
        output='screen',
        parameters=world_params,
    )

    reservation_node = Node(
        package='reservation_server',
        executable='reservation_node',
        name='reservation_node',
        output='screen',
        condition=IfCondition(LaunchConfiguration('use_router')),
    )

    group1 = [world_server, reservation_node]

    # ── Group 2 — planners (after 2 s) ────────────────────────────────────────
    allocator_node = Node(
        package='WarehouseAllocator',
        executable='allocator_node',
        name='allocator_node',
        output='screen',
        parameters=[allocator_cfg],
    )

    router_node = Node(
        package='WarehouseRouter',
        executable='router_node',
        name='router_node',
        output='screen',
        parameters=[router_cfg],
        condition=IfCondition(LaunchConfiguration('use_router')),
    )

    group2 = TimerAction(period=2.0, actions=[allocator_node, router_node])

    # ── Group 3 — local controllers + deadlock detector (after 4 s) ───────────
    # WorldServer CommandSubscriber listens on /agents/agent{N}/cmd_vel (no underscore).
    # OrcaNode publishes to /agents/agent_{N}/cmd_vel (with underscore).
    # Remap at launch so ORCA's output reaches WorldServer.
    orca_nodes = [
        Node(
            package='local_controller_orca',
            executable='orca_node',
            name=f'orca_agent_{i}',
            output='screen',
            parameters=[{'agent_id': f'agent_{i}',
                         'control_mode': control_mode}],
            remappings=[
                (f'/agents/agent_{i}/cmd_vel', f'/agents/agent{i}/cmd_vel'),
            ],
            condition=IfCondition(LaunchConfiguration('use_orca')),
        )
        for i in range(num_agents)
    ]

    deadlock_detector = Node(
        package='warehouse_bringup',
        executable='deadlock_detector',
        name='deadlock_detector',
        output='screen',
    )

    group3 = TimerAction(period=4.0, actions=orca_nodes + [deadlock_detector])

    # ── Group 4 — orchestration layer (after 5 s) ─────────────────────────────
    scenario_runner = Node(
        package='warehouse_bringup',
        executable='scenario_runner',
        name='scenario_runner',
        output='screen',
        parameters=[
            scenario_cfg,
            {
                'seed': int(seed),
                'num_agents': num_agents,
                'policy_tag': policy_tag,
                'map_name': map_name,
                'run_duration_s': float(run_duration_s),
                'output_dir': output_dir,
                'num_orders': num_orders,
                'order_spawn_interval_s': order_spawn_interval_s,
                'use_router': LaunchConfiguration('use_router'),
                'use_orca':   LaunchConfiguration('use_orca'),
            },
        ],
    )

    kpi_accumulator = Node(
        package='warehouse_bringup',
        executable='kpi_accumulator',
        name='kpi_accumulator',
        output='screen',
        parameters=[
            scenario_cfg,
            {'num_agents': num_agents, 'output_dir': output_dir},
        ],
    )

    group4 = TimerAction(period=5.0, actions=[scenario_runner, kpi_accumulator])

    # ── Optional: RViz ────────────────────────────────────────────────────────
    rviz_cfg = os.path.join(pkg_bringup, 'rviz', 'warehouse.rviz')
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_cfg],
        condition=IfCondition(use_rviz),
        output='screen',
    )

    # ── Optional: rosbag recording ────────────────────────────────────────────
    # Hard process-level timeout: shut down if scenario_runner SIGTERM never arrives
    shutdown_timer = TimerAction(
        period=float(run_duration_s) + 40.0,
        actions=[
            LogInfo(msg='[bringup] run_duration_s + 40s elapsed — shutting down'),
            Shutdown(reason='run_duration_s + 40s elapsed'),
        ],
    )

    actions = group1 + [group2, group3, group4, rviz_node, shutdown_timer]

    if record_bag.lower() in ('true', '1', 'yes'):
        record_script = os.path.join(pkg_bringup, 'scripts', 'record_run.sh')
        bag_action = TimerAction(
            period=5.5,
            actions=[
                OpaqueFunction(
                    function=lambda ctx, *a, **kw: _start_bag(
                        record_script, run_id, output_dir))
            ],
        )
        actions.append(bag_action)

    return actions


def _find_ws_root(pkg_share: str) -> str:
    """Walk up from pkg_share until we find a 'scenarios' sibling directory."""
    path = pkg_share
    for _ in range(8):
        parent = os.path.dirname(path)
        if os.path.isdir(os.path.join(parent, 'scenarios')):
            return parent
        path = parent
    return os.path.dirname(pkg_share)


def _start_bag(script: str, run_id: str, output_dir: str):
    subprocess.Popen(
        ['bash', script, run_id, output_dir],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return []


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('num_agents', default_value='5',
                              description='Number of warehouse agents'),
        DeclareLaunchArgument('seed', default_value='42',
                              description='Random seed for reproducibility'),
        DeclareLaunchArgument('policy_tag', default_value='full',
                              description='Run label: baseline|whca_only|whca_tokens|full'),
        DeclareLaunchArgument('control_mode', default_value='active',
                              description='ORCA mode: shadow|active'),
        DeclareLaunchArgument('use_rviz', default_value='true',
                              description='Launch RViz2'),
        DeclareLaunchArgument('record_bag', default_value='false',
                              description='Record rosbag for this run'),
        DeclareLaunchArgument('output_dir', default_value='/tmp/warehouse_runs',
                              description='Directory for KPI CSV and bags'),
        DeclareLaunchArgument('run_duration_s', default_value='120.0',
                              description='Simulation run duration in seconds'),
        DeclareLaunchArgument('scenario_file', default_value='',
                              description='Path to scenario YAML (empty=default)'),
        DeclareLaunchArgument('map_name', default_value='warehouse_a',
                              description='Map identifier used in run_id'),
        DeclareLaunchArgument('num_orders', default_value='20',
                              description='Number of orders to spawn per run'),
        DeclareLaunchArgument('order_spawn_interval_s', default_value='3.0',
                              description='Interval between order spawns in seconds'),
        DeclareLaunchArgument('use_router', default_value='true',
                              description='Enable WHCA* router and reservation server'),
        DeclareLaunchArgument('use_tokens', default_value='true',
                              description='Enable token-based corridor access'),
        DeclareLaunchArgument('use_orca', default_value='true',
                              description='Enable ORCA local avoidance nodes'),
        OpaqueFunction(function=launch_setup),
    ])
