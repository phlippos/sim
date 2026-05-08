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
    signal.signal(signal.SIGTERM, shutdown_handler)
    try:
        while rclpy.ok() and not world._finished:
            executor.spin_once(timeout_sec=0.1)
    finally:
        if not world._finished:
            world._finish()
        executor.shutdown()
        for n in nodes:
            try:
                n.destroy_node()
            except Exception:
                pass
        try:
            rclpy.shutdown()
        except Exception:
            pass

if __name__ == "__main__":
    main()
