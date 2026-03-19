from typing import Any

from ClockPublisher import ClockPublisher
from GridMap import GridMap
from HolonomicKinematics import HolonomicKinematics
from DynamicsIntegrator import DynamicsIntegrator
from TfPublisher import TfPublisher
from OdometryPublisher import OdometryPublisher
from PathFollower import PathFollower
from WorldModel import WorldModel
from AgentStatePublisher import AgentStatePublisher
from MissionManager import MissionManager
from FlowFieldPlanner import FlowFieldPlanner
from DebugVisNode import DebugVisNode
import rclpy
from rclpy.node import Node

class WorldNode(Node):

    def __init__(self):
        super().__init__("WorldNode")
        self._clockPublisher : Any = ClockPublisher()
        self._clockPublisher.load()
        self._dt = self._clockPublisher.getDeltaTime()
        self._logEveryNTicks : int
        self._missionManager = MissionManager()

        self._grid = GridMap()
        self._world = WorldModel(self._grid)
        self._world.init()
        self._kin = HolonomicKinematics()
        self._integrator = DynamicsIntegrator(
            world = self._world,
            kinematics = self._kin,
            dt = self._dt
        )
        self._flowFieldPlanner = FlowFieldPlanner(self._grid)
        self._tfPublisher = TfPublisher()
        self._odometryPublisher = OdometryPublisher()
        self._pathFollower = PathFollower(self._grid)
        self._agentStatePublisher = AgentStatePublisher()
        self._timer = self.create_timer(self._dt, self._onTick)
        

        # ── Spawn agent 0 at cell (2, 4) and register with MissionManager ──
        # spawnAgent validates the cell, converts to world coords, creates the
        # Agent, inserts it into WorldModel, and calls registerAgent().
        spawned = self._missionManager.spawnAgent(
            world=self._world,
            agentId=0,
            cx=2, cy=4,
            grid=self._grid,
        )
        self._debugVisNode0 = DebugVisNode(self._world, 0)
        if not spawned:
            self.get_logger().error("Failed to spawn agent 0 – check cell (2,4) is free")
        spawned = self._missionManager.spawnAgent(
            world=self._world,
            agentId=1,
            cx=1, cy=4,
            grid=self._grid,
        )
        self._debugVisNode1 = DebugVisNode(self._world, 1)
        if not spawned:
            self.get_logger().error("Failed to spawn agent 0 – check cell (2,4) is free")
        # ── Register goals in FlowFieldPlanner ──
        # goalId 0 → pickup station at cell (5, 2)
        # goalId 1 → dropoff station at cell (7, 5)
        # Adjust cell coordinates to match free cells in your map.
        self._flowFieldPlanner.addGoal(goalId=0, cx=5, cy=2)
        self._flowFieldPlanner.addGoal(goalId=1, cx=7, cy=5)

        self._flowFieldPlanner.addGoal(goalId=2, cx=7, cy=3)
        self._flowFieldPlanner.addGoal(goalId=3, cx=7, cy=5)
        # ── Create an order and let MissionManager auto-assign it to agent 0 ──
        # createOrder() pushes the order onto the queue; the auto-assign logic
        # in MissionManager.update() will hand it to the first idle agent.
        self._missionManager.createOrder(pickup_goal=0, dropoff_goal=1)
        self._missionManager.createOrder(pickup_goal=2, dropoff_goal=3)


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
        self._missionManager.update(self._world, self._flowFieldPlanner, current_t, self._dt)
        self._flowFieldPlanner.update(self._world,current_t)
        self._pathFollower.publish_all_for_orca(self._world, current_t, self._dt )
        self._integrator.step(current_t)
        self._world.commitTick()
        snapshot = self._world.getSnapshot()
        self._agentStatePublisher.publish_agent_states(snapshot,self._dt,self._clockPublisher.getTickIndex())
        self._tfPublisher.tick_publish(snapshot)
        #self._odometryPublisher.tick_publish(snapshot)
        self._debugVisNode0.tick_publish(current_t)
        self._debugVisNode1.tick_publish(current_t)

def main():
    rclpy.init(args = None)
    world_node = WorldNode()
    rclpy.spin(world_node)
    rclpy.shutdown()

if __name__ == "__main__":
    main()