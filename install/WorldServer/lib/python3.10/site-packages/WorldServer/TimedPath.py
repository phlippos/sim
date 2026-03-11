"""
Lightweight duck-typed path structures.

These satisfy two consumers simultaneously:

  WorldModel.assignPath():
      timedPath.header.stamp < self._current_t   (stamp must compare with float)

  PathFollower.load_plan() / _stamp_to_sec():
      stamp.sec, stamp.nanosec                    (stamp must have these attrs)
      path.header.stamp, path.header.frame_id
      path.poses[i].header.stamp
      path.poses[i].pose.position.x / .y / .z
      path.poses[i].pose.orientation              (accessed but not critical)

We avoid importing nav_msgs (keeps the planner pure-Python, no ROS2 dep).
"""

from __future__ import annotations
import math


class SimStamp:
    """
    Sim-time timestamp.  Stores float internally.
    Exposes .sec / .nanosec (for PathFollower._stamp_to_sec).
    Supports comparison with float (for WorldModel.assignPath).
    """
    __slots__ = ("_t",)

    def __init__(self, t: float = 0.0):
        self._t = float(t)

    @property
    def sec(self) -> int:
        return int(math.floor(self._t))

    @property
    def nanosec(self) -> int:
        frac = self._t - math.floor(self._t)
        return int(round(frac * 1_000_000_000))

    # ── Comparison with float (WorldModel uses: stamp < current_t) ──
    def _to_float(self, other):
        if isinstance(other, SimStamp):
            return other._t
        return float(other)

    def __lt__(self, other): return self._t <  self._to_float(other)
    def __le__(self, other): return self._t <= self._to_float(other)
    def __gt__(self, other): return self._t >  self._to_float(other)
    def __ge__(self, other): return self._t >= self._to_float(other)
    def __eq__(self, other): return self._t == self._to_float(other)

    def __float__(self):     return self._t
    def __repr__(self):      return f"SimStamp({self._t:.4f})"


class PathHeader:
    __slots__ = ("stamp", "frame_id")

    def __init__(self, stamp: SimStamp = None, frame_id: str = "map"):
        self.stamp = stamp or SimStamp(0.0)
        self.frame_id = frame_id


class Position:
    __slots__ = ("x", "y", "z")

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)


class Orientation:
    __slots__ = ("x", "y", "z", "w")

    def __init__(self, x=0.0, y=0.0, z=0.0, w=1.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
        self.w = float(w)


class SimplePose:
    """Mimics geometry_msgs/Pose: position + orientation."""
    __slots__ = ("position", "orientation")

    def __init__(self, x=0.0, y=0.0, z=0.0, yaw=0.0):
        self.position = Position(x, y, z)
        # Yaw → quaternion (rotation about Z)
        self.orientation = Orientation(
            x=0.0, y=0.0,
            z=math.sin(yaw * 0.5),
            w=math.cos(yaw * 0.5),
        )


class PoseStamped:
    """Mimics geometry_msgs/PoseStamped."""
    __slots__ = ("header", "pose")

    def __init__(self, stamp: SimStamp, x: float, y: float, yaw: float = 0.0):
        self.header = PathHeader(stamp=stamp)
        self.pose = SimplePose(x=x, y=y, z=0.0, yaw=yaw)


class TimedPath:
    """
    Mimics nav_msgs/Path.
    header.stamp = start time of the plan.
    poses = list of PoseStamped.
    """
    __slots__ = ("header", "poses")

    def __init__(self, t0: float, poses: list[PoseStamped], frame_id: str = "map"):
        self.header = PathHeader(stamp=SimStamp(t0), frame_id=frame_id)
        self.poses = poses

    def __len__(self):
        return len(self.poses)

    def __repr__(self):
        return (f"TimedPath(t0={float(self.header.stamp):.2f}, "
                f"waypoints={len(self.poses)})")
