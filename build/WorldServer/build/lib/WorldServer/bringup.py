import sys, os
sys.path.append(os.path.dirname(__file__))

import rclpy
from rclpy.executors import MultiThreadedExecutor

from WorldNode import WorldNode
import signal


def main():
    rclpy.init()

    # Build the orchestrator and its ROS nodes
    world = WorldNode()


    nodes = [
        world._clockPublisher,      # publishes /clock
        world._grid,                # publishes /map
        world._tfPublisher,         # /tf and /tf_static
        world._odometryPublisher,   # /agents/<id>/odom
        world._agentStatePublisher, # /world/agents_state
        world._pathFollower,
        world._cmdSubscriber,       # /agents/<id>/cmd_vel subscriptions
        world,
        *world._debugVisNodes,      # one per spawned agent
    ]

    dt = world._dt

    # Spin them together
    executor = MultiThreadedExecutor()
    for n in nodes:
        executor.add_node(n)


    def shutdown_handler(sig, frame):
        world._finish()

    signal.signal(signal.SIGINT, shutdown_handler)
    try:
        executor.spin()
    finally:
        world._finish()
        for n in nodes:
            n.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
