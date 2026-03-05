from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster,StaticTransformBroadcaster
import rclpy
from rclpy.node import Node
import math



class TfPublisher(Node):
    def __init__(self):
        super().__init__("TfPublisherNode")
        self._tfDyn = TransformBroadcaster(self)              # /tf
        self._tfStatic = StaticTransformBroadcaster(self)     # /tf_static
        self._staticSent = False
        self._baselinkPrefix = "base_link_"
        self._mapFrame = "map"
        self._odomFrame = "odom"

    def publish_static_map_to_odom_once(self,stamp_msg):
        if self._staticSent :
            return

        t = TransformStamped()
        t.header.stamp = stamp_msg # sim time (/clock)
        t.header.frame_id = self._mapFrame
        t.child_frame_id = self._odomFrame
        t.transform.translation.x = 0.0
        t.transform.translation.y = 0.0
        t.transform.translation.z = 0.0
        t.transform.rotation.x = 0.0
        t.transform.rotation.y = 0.0
        t.transform.rotation.z = 0.0
        t.transform.rotation.w = 1.0

        self._tfStatic.sendTransform(t)
        self._staticSent = True

    def publish_dynamic_odom_to_base_links(self, snapshot,stamp_msg):

        transforms = []
        agentSnaps = snapshot.agents

        for agentSnap in agentSnaps:
            x = agentSnap.x
            y = agentSnap.y
            yaw = agentSnap.theta
            agentId = agentSnap.agentId
            # yaw normalize (-pi, pi]
            yaw = math.atan2(math.sin(yaw), math.cos(yaw))

            ts = TransformStamped()
            ts.header.stamp = stamp_msg
            ts.header.frame_id = "odom"
            ts.child_frame_id = f"{self._baselinkPrefix}{agentId}"
            ts.transform.translation.x = float(x)
            ts.transform.translation.y = float(y)
            ts.transform.translation.z = 0.0

            # 2D yaw -> quaternion (z ekseni etrafında)
            ts.transform.rotation.x = 0.0
            ts.transform.rotation.y = 0.0
            ts.transform.rotation.z = math.sin(yaw * 0.5)
            ts.transform.rotation.w = math.cos(yaw * 0.5)

            transforms.append(ts)

        self._tfDyn.sendTransform(transforms)
    
    def tick_publish(self, tick_snapshot):
        stamp_msg = self.get_clock().now().to_msg()

        self.publish_static_map_to_odom_once(stamp_msg)
        self.publish_dynamic_odom_to_base_links(tick_snapshot, stamp_msg)

def main():
    rclpy.init(args = None)
    tf_pub = TfPublisher()
    rclpy.spin(tf_pub)
    rclpy.shutdown()

if __name__ == "__main__":
    main()