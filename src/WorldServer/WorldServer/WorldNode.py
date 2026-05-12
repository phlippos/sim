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
from Avoidance.AvoidanceFactory import AvoidanceFactory
from CommandSubscriber import CommandSubscriber

import rclpy
from rclpy.node import Node
from warehouse_msgs.msg import KPISummary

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
        # NOTE: full KPI config is applied below after ScenarioConfig is loaded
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
        ff = self._cfg.flowfield_config
        self._flowFieldPlanner = FlowFieldPlanner(self._grid, config={
            "dt_plan":                  ff.dt_plan,
            "goal_reach_dist":          ff.goal_reach_dist,
            "congestion_weight":        ff.congestion_weight,
            "congestion_decay":         ff.congestion_decay,
            "congestion_incr":          ff.congestion_incr,
            "stationary_threshold":     ff.stationary_threshold,
            "corridor_arbitration":     ff.corridor_arbitration,
            "field_recompute_interval": ff.field_recompute_interval,
            "replan_cooldown_frames":   ff.replan_cooldown_frames,
            "reservation":              self._cfg.policy.reservation,
        })
        self._flowFieldPlanner.set_kpi(self._kpi)
        self._tfPublisher      = TfPublisher()
        self._odometryPublisher = OdometryPublisher()
        self._pathFollower     = PathFollower(self._grid)
        self._agentStatePublisher = AgentStatePublisher()
        avoidance_name = getattr(self._cfg.policy, 'avoidance', 'none')
        self.get_logger().info(f"policy : {self._cfg.policy}")
        self.get_logger().info(f"avoidance_name : {self._cfg.policy.avoidance}")
        ac = self._cfg.avoidance_config
        self._avoidance = AvoidanceFactory.create(avoidance_name, {
            "tau":             ac.tau,
            "neighbor_dist":   ac.neighbor_dist,
            "max_neighbors":   ac.max_neighbors,
            "safety_buffer":   ac.safety_buffer,
            "min_speed":       ac.min_speed,
            "stall_threshold": ac.stall_threshold,
            "stall_perturb":   ac.stall_perturb,
            "reservation":     self._cfg.policy.reservation,
        })
        self.get_logger().info(f"[WorldNode] Policy: {self._avoidance.name()}")
        # ── Station registry ──────────────────────────────────────────────────
        self._registry = StationRegistry()
        self._registry.loadFromConfig(self._cfg)
        self._registry.registerGoals(self._flowFieldPlanner)

        self._missionManager = MissionManager(self._kpi, self._registry, self._grid, {
            "battery_enabled": self._cfg.battery.enabled,
            "assignment":      self._cfg.policy.assignment,
        })

        # Give avoidance access to the grid (needed for corridor diagnostics).
        self._avoidance.setGrid(self._grid)

        self.get_logger().info(
            f"[WorldNode] reservation={'ON' if self._cfg.policy.reservation else 'OFF'}, "
            f"assignment={self._cfg.policy.assignment}"
        )

        # ── Spawn agents ──────────────────────────────────────────────────────
        self._spawner = AgentSpawner(self._cfg, self._registry)
        spawned_ids: List[int] = self._spawner.spawnAll(
            self._world, self._missionManager, self._grid
        )
        if not spawned_ids:
            self.get_logger().error("[WorldNode] No agents spawned — check scenario config")

        # ── Debug visualisation (one node per spawned agent) ─────────────────
        self._debugVisNodes: List[DebugVisNode] = [
            DebugVisNode(self._world, aid) for aid in spawned_ids
        ]

        # ── External cmd_vel subscriber ───────────────────────────────────────
        self._cmdSubscriber = CommandSubscriber()
        for aid in spawned_ids:
            self._cmdSubscriber.register_agent(str(aid))

        # ── Order generator ───────────────────────────────────────────────────
        self._orderGenerator = OrderGenerator(self._cfg, self._registry)

        # ── KPI config from scenario (output dir + safety/gridlock thresholds) ──
        m = self._cfg.metrics
        self._kpi._output_dir = f"results/{self._cfg.scenario.name}/"
        self._kpi._collision_mult = m.collision_radius_multiplier
        # Convert seconds → frames using the simulation dt
        self._kpi._gridlock_threshold = int(m.gridlock_threshold_sec / self._cfg.scenario.dt)

        self._max_sim_time = self._cfg.scenario.duration
        self._finished = False
        # ── KPI telemetry publisher (1 Hz) ───────────────────────────────────
        self._kpi_pub = self.create_publisher(KPISummary, "/telemetry/kpis", 10)
        self._kpi_timer = self.create_timer(1.0, self._publish_kpi_summary)

        # ── Start tick timer ──────────────────────────────────────────────────
        self._timer = self.create_timer(self._dt, self._onTick)

        self._log = print

    def _onTick(self):
        if self._finished:
            self._finish()
            return

        self._clockPublisher.tickOnce()
        current_t = self._clockPublisher.getCurrentT()

        if current_t >= self._max_sim_time:
            self._finish(current_t)
            return

        self._kpi.beginTick(current_t, self._dt)
        self._world.beginTick(current_t)

        # Deferred spawns: try to place any queued agents now that space may have opened.
        if self._spawner.hasPending():
            new_ids = self._spawner.tickSpawn(
                self._world, self._missionManager, self._grid, current_t
            )
            if new_ids:
                self.get_logger().info(f"[WorldNode] Deferred spawn: agents {new_ids}")

        self._orderGenerator.update(current_t, self._dt, self._missionManager)
        self._missionManager.update(self._world, self._flowFieldPlanner, current_t, self._dt)
        # Steps 1-3: congestion update, replan triggers, corridor arbitration
        self._flowFieldPlanner.update(self._world, current_t)
        # Step 4: compute preferred velocities from flow-field
        preferred = self._pathFollower.computeAllPreferred(self._world, current_t, self._dt)
        # Step 3 (apply): zero out preferred for corridor-blocked agents
        blocked = self._flowFieldPlanner.getBlockedAgents()
        for aid in blocked:
            if aid in preferred:
                preferred[aid] = (0.0, 0.0, preferred[aid][2])
        # External cmd_vel overrides: replace preferred for any agent that has
        # sent an external command (fresh → use it; timed-out → zero it).
        ext = self._cmdSubscriber.get_all_commands()
        for aid, (wx, wy, omega) in ext.items():
            preferred[aid] = (wx, wy, omega)
        # Steps 5-7: asymmetry injection + ORCA/RVO/VO solve + hard overlap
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

        # Per-100-tick debug summary
        tick_idx = self._clockPublisher.getTickIndex()
        if tick_idx % 100 == 0:
            completed = self._missionManager.getTotalCompleted()
            lines = [f"[DBG t={current_t:.1f}] completed={completed}"]
            for aid in sorted(self._world._agents.keys()):
                agent = self._world._agents[aid]
                p = agent.getPose()
                c = agent.getControl()
                mm = self._missionManager.getAgentMission(aid)
                leg = mm.leg.value if mm else "?"
                goal = self._flowFieldPlanner.getAgentGoalId(aid)
                lines.append(
                    f"  a{aid} pos=({p.x:.2f},{p.y:.2f}) "
                    f"state={agent.getState()} ctrl=({c.wx:.2f},{c.wy:.2f}) "
                    f"leg={leg} goal={goal}"
                )
            print("\n".join(lines), flush=True)

    def _publish_kpi_summary(self) -> None:
        s = self._kpi.computeSummary()
        op = s["operations"]
        sa = s["safety"]
        ut = s["utilization"]
        qu = s["quality"]

        msg = KPISummary()
        msg.run_id                    = self._cfg.scenario.name
        msg.throughput_orders_per_h   = float(op["throughput_per_hour"])
        msg.cycle_time_p50            = float(op["cycle_time_p50"])
        msg.cycle_time_p95            = float(op["cycle_time_p95"])
        msg.ttc_p5                    = float(sa["ttc_p5"])
        msg.min_dist_p5               = float(sa["min_distance_p5"])
        msg.gridlock_count            = int(sa["gridlock_count"])
        msg.station_queue_p95         = float(op["queue_time_p95"])
        msg.utilization_pct           = float(ut["average_pct"])
        msg.density_p95               = float(qu["density_p95"])
        msg.gini_workload             = float(qu["gini"])
        msg.schedule_adherence_mean_s = float(op["schedule_adherence_mean_s"])
        self._kpi_pub.publish(msg)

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
        self._kpi_timer.cancel()
def main():
    rclpy.init(args = None)
    world_node = WorldNode()
    rclpy.spin(world_node)
    rclpy.shutdown()

if __name__ == "__main__":
    main()