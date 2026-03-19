import rclpy
from rclpy.node import Node
from visualization_msgs.msg import MarkerArray, Marker
from WorldModel import WorldModel
from builtin_interfaces.msg import Time as TimeMsg
from builtin_interfaces.msg import Duration as DurationMsg
from geometry_msgs.msg import Point
from std_msgs.msg import ColorRGBA

class DebugVisNode(Node):
    def __init__(self, WorldModel : WorldModel, agentId : int):
        super().__init__("debug_vis_node")
        self.get_logger().info("DebugVisNode initialized")
        self.world_model = WorldModel
        self.agentId = agentId
        self.path_marker_array_publisher = self.create_publisher(
            MarkerArray,
            f"/world/debug/path_marker_array{agentId}",
            10
        )
        self.agent_marker_array_publisher = self.create_publisher(
            MarkerArray,
            f"/world/debug/agent_marker_array{agentId}",
            10
        )
    
    def tick_publish(self, current_time: float):
        self.publishAgentMarkerArray(current_time)
        self.publishPathMarkerArray(current_time)
        
    def publishAgentMarkerArray(self, current_time: float):
        marker_array = self.create_agent_marker_array(current_time)
        if marker_array is None:
            return
        self.agent_marker_array_publisher.publish(marker_array)
        #self.get_logger().info(f"Published marker array for agent {self.agentId}")

    def publishPathMarkerArray(self, current_time: float):
        assigned_path = self.get_assigned_path()
        if assigned_path != None:
            marker_array = self.create_path_marker_array(assigned_path, current_time)
            if marker_array is None:
                return
            self.path_marker_array_publisher.publish(marker_array)
        #self.get_logger().info(f"Published marker array for agent {self.agentId}")

    def get_assigned_path(self):
        assigned_path = self.world_model.getAssignedPath(self.agentId)
        if assigned_path != None :
            timed_path = assigned_path["timedPath"]
            return timed_path
        return None
        
    def create_path_marker_array(self, timed_path, current_time: float):
        marker_array = MarkerArray()

        marker = Marker()
        marker.header.stamp = TimeMsg(
            sec=timed_path.header.stamp.sec,
            nanosec=timed_path.header.stamp.nanosec
        )
        marker.header.frame_id = timed_path.header.frame_id
        marker.type = Marker.LINE_STRIP
        marker.action = Marker.ADD
        marker.ns = "debug_path"
        marker.id = 0
        # pose stays at identity for LINE_STRIP
        marker.pose.orientation.w = 0.1
        marker.scale.x = 0.05  # line width in meters — 1.0 was likely way too thick
        marker.color.r = 1.0
        marker.color.g = 0.0
        marker.color.b = 0.0
        marker.color.a = 1.0
        marker.lifetime = DurationMsg(sec=1, nanosec=0)

        from geometry_msgs.msg import Point
        for pose_stamped in timed_path.poses:
            p = Point()
            p.x = pose_stamped.pose.position.x
            p.y = pose_stamped.pose.position.y
            p.z = pose_stamped.pose.position.z
            marker.points.append(p)

        marker_array.markers.append(marker)
        return marker_array

    def create_agent_marker_array(self, current_time: float):
        marker_array = MarkerArray()
        agent_pose_marker = Marker()
        agent_pose_marker.header.stamp = TimeMsg(
            sec=int(current_time),
            nanosec=0
        )
        agent = self.world_model.getAgent(self.agentId)
        agent_pose_marker.header.frame_id = "map"
        agent_pose_marker.type = Marker.SPHERE
        agent_pose_marker.action = Marker.ADD
        agent_pose_marker.ns = "debug_agent"
        agent_pose_marker.id = 0
        agent_pose_marker.pose.position.x = agent.getPose().x
        agent_pose_marker.pose.position.y = agent.getPose().y
        agent_pose_marker.pose.position.z = 0.0
        agent_pose_marker.pose.orientation.w = 1.0
        agent_pose_marker.scale.x = 0.15
        agent_pose_marker.scale.y = 0.15
        agent_pose_marker.scale.z = 0.1
        color = ColorRGBA()
        match agent.getState():
            case 0:
                color.r = 0.0
                color.g = 1.0
                color.b = 0.0
                color.a = 0.5
            case 1:
                color.r = 0.0
                color.g = 0.0
                color.b = 1.0
                color.a = 1.0
            case 2:
                color.r = 1.0
                color.g = 0.0
                color.b = 0.0
                color.a = 1.0
        
        agent_pose_marker.color = color
        agent_pose_marker.lifetime = DurationMsg(sec=1, nanosec=0)

        agent_velocity_marker = Marker()
        agent_velocity_marker.header.stamp = TimeMsg(
            sec=int(current_time),
            nanosec=0
        )
        agent_velocity_marker.header.frame_id = "map"
        agent_velocity_marker.type = Marker.ARROW
        agent_velocity_marker.action = Marker.ADD
        agent_velocity_marker.ns = "debug_agent"
        agent_velocity_marker.id = 1
        # Okun başlangıcı = agentın konumu
        start = Point()
        start.x = agent.getPose().x
        start.y = agent.getPose().y
        start.z = 0.0

        # Okun bitişi = konum + hız vektörü (ölçeklendirebilirsin)
        scale_factor = 0.25  # hız okunu büyütmek/küçültmek için
        end = Point()
        end.x = start.x + agent.getControl().wx * scale_factor
        end.y = start.y + agent.getControl().wy * scale_factor
        end.z = 0.0

        agent_velocity_marker.points.append(start)
        agent_velocity_marker.points.append(end)
        agent_velocity_marker.scale.x = 0.03
        agent_velocity_marker.scale.y = 0.03
        agent_velocity_marker.scale.z = 0.03
        agent_velocity_marker.color.r = 0.0
        agent_velocity_marker.color.g = 1.0
        agent_velocity_marker.color.b = 0.0
        agent_velocity_marker.color.a = 1.0
        agent_velocity_marker.lifetime = DurationMsg(sec=1, nanosec=0)
        marker_array.markers.append(agent_velocity_marker)
        marker_array.markers.append(agent_pose_marker)
        return marker_array

def main(args=None):
    rclpy.init(args=args)
    node = DebugVisNode()
    rclpy.spin(node)