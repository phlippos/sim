from ClockPublisher import ClockPublisher
from GridMap import GridMap
from HolonomicKinematics import HolonomicKinematics
from DynamicsIntegrator import DynamicsIntegrator
from TfPublisher import TfPublisher
from OdometryPublisher import OdometryPublisher
from PathFollower import PathFollower
from WorldModel import WorldModel
from AgentStatePublisher import AgentStatePublisher
import rclpy 
from rclpy.node import Node
from Agent import Agent, Pose, Twist

class WorldNode(Node):

    def __init__(self):
        super().__init__("WorldNode")
        self._clockPublisher : Any = ClockPublisher()
        self._clockPublisher.load()
        self._dt = self._clockPublisher.getDeltaTime()
        self._logEveryNTicks : int
        self._grid = GridMap()
        self._world = WorldModel(self._grid)
        self._world.init()
        self._kin = HolonomicKinematics()
        self._integrator = DynamicsIntegrator(
            world = self._world,
            kinematics = self._kin,
            dt = self._dt
        )
        self._tfPublisher = TfPublisher()
        self._odometryPublisher = OdometryPublisher()
        self._pathFollower = PathFollower()
        self._agentStatePublisher = AgentStatePublisher()
        self._timer = self.create_timer(self._dt, self._onTick)
        test = Agent(agentId=0, pose=Pose(1.25, 1.25, 0.0),
             twist=Twist(0.0, 0.0, 0.0),
             maxSpeed=1.5, maxAccel=2.0, maxTurn=3.14,
             alphaMax=6.28, radius=0.15)
        self._world.upsertAgent(test)


    def _onTick(self):
        """
            Tick loop contract (single-threaded, fixed-step, deterministic):
            Runs exactly once every dt and advances authoritative simulation time. The tick order
            MUST remain:

            1) Advance sim time: t := t + dt, then publish /clock stamped at t (clock is first).
            2) Begin tick: clear per-tick queues and bind the world to this sim timestamp.
            3) Default controls: with no command inputs, force each agent’s desired control to
            (0,0,0) so agents do not drift.
            4) Integrate: step dynamics for all agents in sorted agent_id order; apply kinematic
            clamps; propose pose updates; reject moves into blocked map cells; queue updates.
            5) Commit: atomically apply queued updates and produce a TickSnapshot for publishing.
            6) Publish (all stamped at this tick’s sim time t): TF (map→odom static once at startup,
            odom→base_link_<id> per agent), Odometry per agent, optional aggregated state.
            7) Diagnostics: measure wall time for the tick; warn if it exceeds threshold; log a
            summary every N ticks. Do not change dt or "catch up" when overrunning.

            Correctness criteria: /clock increments by exactly dt, all published stamps equal the
            current sim time, agents remain still with zero controls, and agent iteration/publishing
            order is deterministic (sorted by agent_id).
            A[WorldNode._onTick] --> B[ClockPublisher.tickOnce<br/>publish /clock first]
            B --> C[Get sim time t<br/>(needs getter)]
            C --> D[WorldModel.forEachAgent<br/>agent.setControl(0,0,0)]
            D --> E[DynamicsIntegrator.step(t)]
            E --> E1[world.beginTick(t)]
            E1 --> E2[for agent_id in sorted order]
            E2 --> E3[read agent.getControl or zero-if-IDLE]
            E3 --> E4[HolonomicKinematics.integrate]
            E4 --> E5[GridMap worldToCell/isFree gate]
            E5 --> E6[world.enqueueUpsertAgent]
            E6 --> E7[world.commitTick -> TickSnapshot]
            E7 --> F[Publish from snapshot<br/>tf/odom/state]
            F --> G[Diagnostics]
        """
        
        self._clockPublisher.tickOnce() # advances sim time and publish /clock
        current_t = self._clockPublisher.getCurrentT()
        self._world.beginTick(current_t)
        self._pathFollower.publish_all_for_orca(self._world, current_t, self._dt )
        self._integrator.step(current_t)
        self._world.commitTick()
        snapshot = self._world.getSnapshot()
        self._agentStatePublisher.publish_agent_states(snapshot,self._dt,self._clockPublisher.getTickIndex())
        self._tfPublisher.tick_publish(snapshot)
        #self._odometryPublisher.tick_publish(snapshot)

def main():
    rclpy.init(args = None)
    world_node = WorldNode()
    rclpy.spin(world_node)
    rclpy.shutdown()

if __name__ == "__main__":
    main()