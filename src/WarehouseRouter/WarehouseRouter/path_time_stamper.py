from builtin_interfaces.msg import Time
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path


class PathTimeStamper:

    @staticmethod
    def stamp(agent_id: str, cells: list, t0: Time, dt: float,
              grid_map_meta) -> Path:
        """
        Convert a GridCell list to a time-stamped nav_msgs/Path.

        World position: origin + (cell + 0.5) * resolution.
        Stamp for step i: t0 + i * dt (nanosecond precision).
        """
        path = Path()
        path.header.frame_id = 'map'
        if t0 is not None:
            path.header.stamp = t0

        res = grid_map_meta.resolution
        ox = grid_map_meta.origin.position.x
        oy = grid_map_meta.origin.position.y

        dt_ns = int(dt * 1e9)

        for i, cell in enumerate(cells):
            pose = PoseStamped()
            pose.header.frame_id = 'map'

            total_ns = t0.nanosec + i * dt_ns
            pose.header.stamp.sec = t0.sec + total_ns // 1_000_000_000
            pose.header.stamp.nanosec = total_ns % 1_000_000_000

            pose.pose.position.x = ox + (cell.x + 0.5) * res
            pose.pose.position.y = oy + (cell.y + 0.5) * res
            pose.pose.position.z = 0.0
            pose.pose.orientation.w = 1.0

            path.poses.append(pose)

        return path
