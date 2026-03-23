import rclpy
from rclpy.node import Node
from rclpy.clock import Clock as RosClock
from rclpy.clock import ClockType
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy
from rosgraph_msgs.msg import Clock
from rclpy.time import Time

import time
import warnings

from Config import *

class ClockPublisher(Node):


    def __init__(self):
        super().__init__("ClockPublisherNode", 
            parameter_overrides= [ rclpy.parameter.Parameter("use_sim_time", value=True)]
        )
        self._dt : float
        self._dt_ns : int
        self._startTime : float
        self._realTimeFactor : float
        self._tickIndex : int
        self._current_t : float
        self._current_t_ns : int
        self._steadyClock : RosClock
        self._wallStartTime : float
        self._wall_dt : float
        self._wallNextDeadline : float
        self._warnIfTickExceedsMs : float
        self._publishClockAtBeginOfTick : bool

    def load(self):    
        self._dt = Config.__get__("DELTA_TIME")
        self._dt_ns = int(round(self._dt * 1_000_000_000))
        self._startTime = 0.0
        self._realTimeFactor = Config.__get__("REAL_TIME_FACTOR")
        self._tickIndex = 0
        self._current_t = self._startTime
        self._current_t_ns = int(round(self._current_t * 1_000_000_000))
        self._steadyClock = RosClock(clock_type = ClockType.STEADY_TIME)
        self._wallStartTime_ns = self._steadyClock.now().nanoseconds
        self._wall_dt_ns = int(round(self._dt_ns / self._realTimeFactor))
        self._wall_dt = self._dt / self._realTimeFactor
        self._wallNextDeadline_ns = self._wallStartTime_ns + self._wall_dt_ns
        self._warnIfTickExceedsMs = self._dt * 1000
        self._publishClockAtBeginOfTick = True
            
        self.setupPublisherAndQOS()
        
        self.validateConfiguration()
    #------------------- Getter/Setter
    def getDeltaTime(self):
        return self._dt
    def getCurrentT(self):
        return self._current_t
    def getTickIndex(self):
        return self._tickIndex
    #------------------- Validation
    def validateConfiguration(self) -> bool:
        if not self._dt > 0.0:
            raise ValueError(f"dt must be > 0.")
        if not self._startTime >= 0:
            raise ValueError(f"start time must be >= 0")
        if not self._realTimeFactor > 0.0:
            raise ValueError(f"real time factor must be > 0.")
        if not self._publishClockAtBeginOfTick:
            raise ValueError(f"publish clock at begin of tick must be true to preserve ordering contract clock -> work -> outputs")
        if not self._warnIfTickExceedsMs >= 0.0:
            raise ValueError(f"tick exceeds ms must be  >= 0.0 got : {self._warnIfTickExceedsMs}")
        if not (self._dt >= 0.0 and self._dt <= 1.0): # sanity bounds
            raise ValueError(f"sanity bounds error dt : {self._dt}")

        return True
    
    def setupPublisherAndQOS(self): 
        qos = QoSProfile(
                depth = 1,
                reliability = ReliabilityPolicy.BEST_EFFORT,
                durability = DurabilityPolicy.VOLATILE,
            )
        self._clockPublisher = self.create_publisher(Clock,"/clock",qos)

    def publishClock(self, msg):
        if msg is not None:
            self._clockPublisher.publish(msg)
        else:
            raise ValueError(f"clock msg is none")


    
    def tickOnce(self):
        self._wallStartTime_ns = self._steadyClock.now().nanoseconds
        t_next_ns = self.computeNextSimTime()

        clockMsg = Clock()
        clockMsg.clock = Time(nanoseconds=t_next_ns, clock_type=ClockType.ROS_TIME).to_msg()

        self.publishClock(clockMsg)
        
        self._current_t += self._dt
        self._current_t_ns = t_next_ns
        
        self._tickIndex += 1
        
        self._wallNextDeadline_ns = self._steadyClock.now().nanoseconds

        timeElapsed_ns = self._wallNextDeadline_ns - self._wallStartTime_ns
        timeElapsed_s = timeElapsed_ns / 1e9

        overrun_s = timeElapsed_s - self._wall_dt
        
        if overrun_s > (self._warnIfTickExceedsMs / 1000):
            warnings.warn(f"Tick overran by {overrun_s*1000:.2f} ms")

    def computeNextSimTime(self) -> int:
        t_next_ns = self._current_t_ns + self._dt_ns
        return t_next_ns
        
def main():
    rclpy.init(args = None)
    clock_pub = ClockPublisher()
    clock_pub.load()
    rclpy.spin(clock_pub)
    rclpy.shutdown()

if __name__ == "__main__":
    main()