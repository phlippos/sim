from nav_msgs.msg import Odometry
import rclpy 
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
import math




class OdometryPublisher(Node):
    def __init__(self):
        super().__init__("OdometryPublisherNode")
        self._publishers = dict()
        self._frameId = "odom"
        self._childFramePrefix = "base_link_"
        self.qos = QoSProfile(
                depth = 10,
                reliability = ReliabilityPolicy.RELIABLE,
                durability = DurabilityPolicy.VOLATILE,
            )

    def setupPublisher(self,agentId):
        if agentId not in self._publishers.keys():
            self._publishers[agentId] = self.create_publisher(
                Odometry,
                f"/agents/agent{agentId}/odom",
                self.qos
            )

    def publishOdom(self, stampMsg, snapshot):
        agentSnaps = snapshot.agents

        for agentSnap in agentSnaps:

            agentId = agentSnap.agentId

            x = agentSnap.x
            y = agentSnap.y 
            yaw = agentSnap.theta

            wx = agentSnap.wx
            wy = agentSnap.wy
            omega = agentSnap.omega

            self.setupPublisher(agentSnap.agentId)

            yaw = math.atan2(math.sin(yaw), math.cos(yaw))

            odom = Odometry()
            
            odom.header.stamp = stampMsg
            odom.header.frame_id = self._frameId

            odom.child_frame_id = f"{self._childFramePrefix}{agentId}"

            odom.pose.pose.position.x = float(x)
            odom.pose.pose.position.y = float(y)
            odom.pose.pose.position.z = 0.0
            odom.pose.pose.orientation.x = 0.0
            odom.pose.pose.orientation.y = 0.0
            odom.pose.pose.orientation.z = math.sin(yaw * 0.5)
            odom.pose.pose.orientation.w = math.cos(yaw * 0.5)

            odom.twist.twist.linear.x = float(wx)
            odom.twist.twist.linear.y = float(wy)
            odom.twist.twist.linear.z = 0.0
            odom.twist.twist.angular.x = 0.0
            odom.twist.twist.angular.y = 0.0
            odom.twist.twist.angular.z = float(omega)

            self._publishers[agentId].publish(odom)
        
    def tick_publish(self, tick_snapshot):
        stamp_msg = self.get_clock().now().to_msg()
        self.publishOdom(stamp_msg,tick_snapshot)

def main():
    rclpy.init(args = None)
    odom_pub = OdometryPublisher()
    rclpy.spin(odom_pub)
    rclpy.shutdown()

if __name__ == "__main__":
    main()