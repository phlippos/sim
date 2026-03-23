import os
from typing import Any, List

from ClockPublisher import ClockPublisher
from Config import Config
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
from ScenarioConfig import ScenarioConfig
from StationRegistry import StationRegistry
from AgentSpawner import AgentSpawner
from OrderGenerator import OrderGenerator
from WarehouseTools import KPIAccumulator

import rclpy
from rclpy.node import Node

# Default scenario loaded when no ROS2 parameter is provided.
_DEFAULT_SCENARIO = os.path.join(
    os.path.dirname(__file__),
    "..", "..", "..", "scenarios", "scenario_10x8_mid_s0.yaml"
)

class WorldNode(Node):

    def __init__(self):
        super().__init__("WorldNode")
        self._kpi = KPIAccumulator(config={
            "output_dir": "results/s0_mapA_high/"
        })
        # ── Load scenario config ──────────────────────────────────────────────
        self.declare_parameter("scenario_file", _DEFAULT_SCENARIO)
        scenario_path = self.get_parameter("scenario_file").get_parameter_value().string_value
        scenario_path = os.path.realpath(scenario_path)
        self.get_logger().info(f"[WorldNode] Loading scenario: {scenario_path}")

        self._cfg = ScenarioConfig.fromFile(scenario_path)
        self.get_logger().info(f"[WorldNode] {self._cfg}")

        # Resolve map file relative to workspace root (parent of scenarios/)
        workspace_root = os.path.dirname(os.path.dirname(scenario_path))
        map_path = os.path.realpath(
            os.path.join(workspace_root, self._cfg.map.file)
        )
        Config.__config__["MAP_FILE_PATH"] = map_path
        self.get_logger().info(f"[WorldNode] Map: {map_path}")

        # ── Core infrastructure ───────────────────────────────────────────────
        self._clockPublisher : Any = ClockPublisher()
        self._clockPublisher.load()
        self._dt = self._clockPublisher.getDeltaTime()

        self._missionManager = MissionManager(self._kpi)
        self._grid = GridMap()
        self._world = WorldModel(self._grid)
        self._world.init()                          # triggers grid.load()
        self._kin = HolonomicKinematics()
        self._integrator = DynamicsIntegrator(
            world      = self._world,
            kinematics = self._kin,
            dt         = self._dt,
        )
        self._flowFieldPlanner = FlowFieldPlanner(self._grid)
        self._tfPublisher      = TfPublisher()
        self._odometryPublisher = OdometryPublisher()
        self._pathFollower     = PathFollower(self._grid)
        self._agentStatePublisher = AgentStatePublisher()

        # ── Station registry ──────────────────────────────────────────────────
        self._registry = StationRegistry()
        self._registry.loadFromConfig(self._cfg)
        self._registry.registerGoals(self._flowFieldPlanner)

        # ── Spawn agents ──────────────────────────────────────────────────────
        spawner = AgentSpawner(self._cfg, self._registry)
        spawned_ids: List[int] = spawner.spawnAll(
            self._world, self._missionManager, self._grid
        )
        if not spawned_ids:
            self.get_logger().error("[WorldNode] No agents spawned — check scenario config")

        # ── Debug visualisation (one node per spawned agent) ──────────────────
        self._debugVisNodes: List[DebugVisNode] = [
            DebugVisNode(self._world, aid) for aid in spawned_ids
        ]

        # ── Order generator ───────────────────────────────────────────────────
        self._orderGenerator = OrderGenerator(self._cfg, self._registry)



        self._max_sim_time = self._cfg.scenario.duration
        self._finished = False
        # ── Start tick timer ──────────────────────────────────────────────────
        self._timer = self.create_timer(self._dt, self._onTick)

        self._log = print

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
        if(not self._finished):
            self._clockPublisher.tickOnce()
            current_t = self._clockPublisher.getCurrentT()
            if current_t >= self._max_sim_time:
                self._finish(current_t)
                return

            self._kpi.beginTick(current_t, self._dt)
            self._world.beginTick(current_t)
            self._orderGenerator.update(current_t, self._dt, self._missionManager)
            self._missionManager.update(self._world, self._flowFieldPlanner, current_t, self._dt)
            self._flowFieldPlanner.update(self._world, current_t)
            self._pathFollower.publish_all_for_orca(self._world, current_t, self._dt)
            self._integrator.step(current_t)
            self._world.commitTick()
            snapshot = self._world.getSnapshot()
            self._agentStatePublisher.publish_agent_states(snapshot, self._dt, self._clockPublisher.getTickIndex())
            self._tfPublisher.tick_publish(snapshot)
            #self._odometryPublisher.tick_publish(snapshot)
            self._kpi.recordAgentStates(self._world)
            self._kpi.endTick(current_t)
            for vis in self._debugVisNodes:
                vis.tick_publish(current_t)
        else : 
            self._kpi.printSummary()
            self._kpi.exportAll()
            return 
    def _finish(self, t=None):
        if self._finished:
            return
        self._finished = True

        if t is None:
            t = self._clockPublisher.getCurrentT()

        self._log(f"[WorldNode] Simulation ended at t={t:.1f}s")

        self._kpi.printSummary()
        self._kpi.exportAll()

        # Timer'ı durdur
        self._timer.cancel()
def main():
    rclpy.init(args = None)
    world_node = WorldNode()
    rclpy.spin(world_node)
    rclpy.shutdown()

if __name__ == "__main__":
    main()