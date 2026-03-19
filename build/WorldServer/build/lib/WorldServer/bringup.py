import sys, os
sys.path.append(os.path.dirname(__file__))

import rclpy
from rclpy.executors import MultiThreadedExecutor

from WorldNode import WorldNode



def main():
    rclpy.init()

    # Build the orchestrator and its ROS nodes
    world = WorldNode()


    nodes = [
        world._clockPublisher,    # publishes /clock
        world._grid,              # publishes /map
        world._tfPublisher,       # /tf and /tf_static
        world._odometryPublisher, # /agents/<id>/odom
        world._agentStatePublisher, # /world/agents_state
        world._pathFollower,
        world,
        world._debugVisNode0,
        world._debugVisNode1,
        # Add others if they are Nodes (e.g., PathFollower) 
    ]

    dt = world._dt

    # Spin them together
    executor = MultiThreadedExecutor()
    for n in nodes:
        executor.add_node(n)

    try:
        executor.spin()
    finally:
        for n in nodes:
            n.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
