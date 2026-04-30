import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context, *args, **kwargs):
    pkg_share = get_package_share_directory('warehouse_bringup')

    scenario_file = LaunchConfiguration('scenario_file').perform(context)
    use_rviz = LaunchConfiguration('use_rviz').perform(context)

    world_server_params = {}
    if scenario_file:
        world_server_params['scenario_file'] = scenario_file

    world_server_node = Node(
        package='WorldServer',
        executable='bringup',
        name='world_server',
        output='screen',
        parameters=[world_server_params] if world_server_params else [],
    )

    rviz_config = os.path.join(pkg_share, 'rviz', 'warehouse.rviz')
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_config],
        condition=IfCondition(use_rviz),
        output='screen',
    )

    return [world_server_node, rviz_node]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'scenario_file',
            default_value='',
            description='Path to scenario YAML; empty = WorldNode built-in default',
        ),
        DeclareLaunchArgument(
            'use_rviz',
            default_value='true',
            description='Launch RViz2 alongside the simulation',
        ),
        OpaqueFunction(function=launch_setup),
    ])
