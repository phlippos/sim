import os
import sys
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
from Avoidance.AvoidanceFactory import AvoidanceFactory

import rclpy
from rclpy.node import Node

# Default scenario loaded when no ROS2 parameter is provided.
_DEFAULT_SCENARIO = os.path.join(
    os.path.dirname(__file__),
    "..", "..", "..", "scenarios", "A_high_S1_ORCA_seed1024.yaml"
)

class WorldNode(Node):

    def __init__(self):
        super().__init__("WorldNode")
        self._kpi = KPIAccumulator(config={
            "output_dir": "results/A_mid_S1_ORCA_seed1024/"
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
        Config.__set__("DELTA_TIME",self._cfg.scenario.dt)
        self.get_logger().info(f"[WorldNode] DELTA TIME: {self._cfg.scenario.dt} ")
        # ── Core infrastructure ───────────────────────────────────────────────
        self._clockPublisher : Any = ClockPublisher()
        self._clockPublisher.load()
        self._dt = self._clockPublisher.getDeltaTime()

        
        self._grid = GridMap()
        # self._world.init() satırından sonra:

        self._world = WorldModel(self._grid)
        self._world.init()                          # triggers grid.load()
        self.get_logger().info(
            f"[WorldNode] Grid loaded: {self._grid.width}x{self._grid.height}, "
            f"file={Config.__get__('MAP_FILE_PATH')}"
        )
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
        avoidance_name = getattr(self._cfg.policy, 'avoidance', 'none')
        self.get_logger().info(f"policy : {self._cfg.policy}")
        self.get_logger().info(f"avoidance_name : {self._cfg.policy.avoidance}")
        self._avoidance = AvoidanceFactory.create(avoidance_name, {
            "tau": 2.0,
            "neighbor_dist": 5.0,
            "max_neighbors": 10,
            "safety_buffer": 0.05,
        })
        self.get_logger().info(f"[WorldNode] Policy: {self._avoidance.name()}")
        # ── Station registry ──────────────────────────────────────────────────
        self._registry = StationRegistry()
        self._registry.loadFromConfig(self._cfg)
        self._registry.registerGoals(self._flowFieldPlanner)

        self._missionManager = MissionManager(self._kpi, self._registry, self._grid)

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

        # ── KPI output dir from scenario name ─────────────────────────────────
        self._kpi._output_dir = f"results/{self._cfg.scenario.name}/"

        self._max_sim_time = self._cfg.scenario.duration
        self._finished = False
        # ── Start tick timer ──────────────────────────────────────────────────
        self._timer = self.create_timer(self._dt, self._onTick)

        self._log = print

    def _onTick(self):
        if self._finished:
            self._finish(current_t)
            return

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
        #self._pathFollower.publish_all_for_orca(self._world, current_t, self._dt)
        preferred = self._pathFollower.computeAllPreferred(self._world, current_t, self._dt)
        self._avoidance.step(self._world, preferred, current_t, self._dt)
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

    def _finish(self, t=None):
        if self._finished:
            return
        self._finished = True

        if t is None:
            t = self._clockPublisher.getCurrentT()

        self._log(f"[WorldNode] Simulation ended at t={t:.1f}s")

        self._kpi.printSummary()
        self._kpi.exportAll()

        self._timer.cancel()
        sys.exit(0)
def main():
    rclpy.init(args = None)
    world_node = WorldNode()
    rclpy.spin(world_node)
    rclpy.shutdown()

if __name__ == "__main__":
    main()