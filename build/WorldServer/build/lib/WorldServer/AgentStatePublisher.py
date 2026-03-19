from warehouse_msgs.msg import AgentState, AgentsStateArray
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose2D, Vector3


class AgentStatePublisher(Node):
    def __init__(self):
        super().__init__("AgentStatePublisherNode")
        self._state_array_publisher = self.create_publisher(
            AgentsStateArray,
            "/world/agents_state",
            10
        )

    def collect_agent_states(self, agent_snapshots):
        agent_states = list()

        for agent_snap in sorted(agent_snapshots, key = lambda a : a.agentId):

            pose = Pose2D()
            pose.x = float(agent_snap.x)
            pose.y = float(agent_snap.y)
            pose.theta = float(agent_snap.theta)

            v_xy = Vector3()
            v_xy.x = float(agent_snap.wx)
            v_xy.y = float(agent_snap.wy)
            v_xy.z = 0.0

            state = AgentState()
            state.agent_id = agent_snap.agentId
            state.pose = pose
            state.v_xy = v_xy
            state.omega = float(agent_snap.omega)
            state.has_active_path = agent_snap.has_active_path
            state.path_version = agent_snap.path_version
            state.state = agent_snap.state
            state.radius = agent_snap.radius

            agent_states.append(state)

        return agent_states

    def publish_agent_states(self, tick_snapshot, dt, tick_index):
        agent_snapshots = tick_snapshot.agents
        states = self.collect_agent_states(agent_snapshots)
        state_array = AgentsStateArray()
        state_array.header.stamp = self.get_clock().now().to_msg()
        state_array.header.frame_id = "map"
        state_array.tick_index = tick_index
        state_array.dt = dt
        state_array.map_hash = tick_snapshot.mapHash
        state_array.map_version = tick_snapshot.mapVersion
        state_array.states = states

        self._state_array_publisher.publish(state_array)


def main():
    rclpy.init(args = None)
    state_pub = AgentStatePublisher()
    rclpy.spin(state_pub)
    rclpy.shutdown()

if __name__ == "__main__":
    main()