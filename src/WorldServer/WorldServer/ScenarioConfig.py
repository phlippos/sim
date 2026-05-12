"""
ScenarioConfig  –  typed access to a scenario YAML file.

Everything else in the experiment infrastructure reads from one config
object.  Load it once, pass it around.

Usage
-----
    cfg = ScenarioConfig.fromFile("scenarios/scenario_10x8_mid_s0.yaml")

    cfg.scenario.seed          # int
    cfg.map.file               # str
    cfg.stations               # list[StationDef]
    cfg.agents.count           # int
    cfg.orders.rate            # float (orders / hour)
    cfg.battery.enabled        # bool
    cfg.policy.name            # str
    cfg.metrics.output_dir     # str
"""

from __future__ import annotations

import yaml
from dataclasses import dataclass, field
from typing import List, Optional


# ─────────────────────────────────────────────────────────
#  Station types
# ─────────────────────────────────────────────────────────

class StationType:
    PICKUP  = "PICKUP"
    DROPOFF = "DROPOFF"
    CHARGER = "CHARGER"
    SPAWN   = "SPAWN"

    _valid = {PICKUP, DROPOFF, CHARGER, SPAWN}

    @classmethod
    def validate(cls, value: str) -> str:
        v = value.upper()
        if v not in cls._valid:
            raise ValueError(f"Unknown station type '{value}'. "
                             f"Valid types: {cls._valid}")
        return v


# ─────────────────────────────────────────────────────────
#  Per-section dataclasses
# ─────────────────────────────────────────────────────────

@dataclass
class StationDef:
    """One station entry from the stations list."""
    station_id:    int
    station_type:  str     # StationType constant
    cx:            int
    cy:            int
    queue_capacity: int    = 3
    service_time:  float   = 1.0

    @classmethod
    def fromDict(cls, d: dict) -> "StationDef":
        return cls(
            station_id     = int(d["id"]),
            station_type   = StationType.validate(str(d["type"])),
            cx             = int(d["cx"]),
            cy             = int(d["cy"]),
            queue_capacity = int(d.get("capacity", 3)),
            service_time   = float(d.get("service_time", 1.0)),
        )


@dataclass
class ScenarioDef:
    name:     str   = "unnamed"
    seed:     int   = 0
    duration: float = 3600.0   # sim seconds
    dt:       float = 0.1

    @classmethod
    def fromDict(cls, d: dict) -> "ScenarioDef":
        return cls(
            name     = str(d.get("name", "unnamed")),
            seed     = int(d.get("seed", 0)),
            duration = float(d.get("duration", 3600.0)),
            dt       = float(d.get("dt", 0.1)),
        )


@dataclass
class MapDef:
    file: str = ""

    @classmethod
    def fromDict(cls, d: dict) -> "MapDef":
        return cls(file=str(d.get("file", "")))


@dataclass
class AgentsDef:
    count:           int        = 1
    spawn_mode:      str        = "fixed"   # "fixed" | "at_chargers" | "random"
    spawn_positions: List       = field(default_factory=list)  # [(cx,cy), ...]
    max_speed:       float      = 1.5
    max_accel:       float      = 2.0
    radius:          float      = 0.15

    @classmethod
    def fromDict(cls, d: dict) -> "AgentsDef":
        raw_pos = d.get("spawn_positions", [])
        positions = []
        for p in raw_pos:
            if isinstance(p, (list, tuple)) and len(p) == 2:
                positions.append((int(p[0]), int(p[1])))
            elif isinstance(p, dict):
                positions.append((int(p["cx"]), int(p["cy"])))
        return cls(
            count           = int(d.get("count", 1)),
            spawn_mode      = str(d.get("spawn_mode", "fixed")),
            spawn_positions = positions,
            max_speed       = float(d.get("max_speed", 1.5)),
            max_accel       = float(d.get("max_accel", 2.0)),
            radius          = float(d.get("radius", 0.15)),
        )


@dataclass
class OrdersDef:
    rate:             float      = 30.0      # orders per hour
    mode:             str        = "poisson" # "poisson" | "fixed_interval" | "burst" | "bursty_poisson"
    pickup_stations:  List[int]  = field(default_factory=list)
    dropoff_stations: List[int]  = field(default_factory=list)
    burst_count:      int        = 10        # used when mode="burst"
    burst_time:       float      = 0.0       # sim seconds, used when mode="burst"
    fixed_interval:   float      = 120.0     # seconds, used when mode="fixed_interval"
    burst_interval_s: float      = 20.0      # seconds between bursts, mode="bursty_poisson"
    burst_n:          int        = 4         # orders per burst, mode="bursty_poisson"

    @classmethod
    def fromDict(cls, d: dict) -> "OrdersDef":
        return cls(
            rate             = float(d.get("rate", 30.0)),
            mode             = str(d.get("mode", "poisson")),
            pickup_stations  = [int(x) for x in d.get("pickup_stations", [])],
            dropoff_stations = [int(x) for x in d.get("dropoff_stations", [])],
            burst_count      = int(d.get("burst_count", 10)),
            burst_time       = float(d.get("burst_time", 0.0)),
            fixed_interval   = float(d.get("fixed_interval", 120.0)),
            burst_interval_s = float(d.get("burst_interval_s", 20.0)),
            burst_n          = int(d.get("burst_n", 4)),
        )


@dataclass
class BatteryDef:
    enabled:          bool  = False
    drain_per_meter:  float = 0.1    # % per meter
    charge_rate:      float = 10.0   # % per second at charger
    low_threshold:    float = 20.0   # % → seek charger
    critical_threshold: float = 5.0  # % → reject new orders

    @classmethod
    def fromDict(cls, d: dict) -> "BatteryDef":
        return cls(
            enabled           = bool(d.get("enabled", False)),
            drain_per_meter   = float(d.get("drain_per_meter", 0.1)),
            charge_rate       = float(d.get("charge_rate", 10.0)),
            low_threshold     = float(d.get("low_threshold", 20.0)),
            critical_threshold= float(d.get("critical_threshold", 5.0)),
        )


@dataclass
class PolicyDef:
    # name:              str   = "S0"
    # orca:              bool  = False
    avoidance:         str = "none"
    reservation:       bool  = False
    assignment:        str   = "fifo"   # "fifo" | "hungarian"
    congestion_weight: float = 0.0

    @classmethod
    def fromDict(cls, d: dict) -> "PolicyDef":
        return cls(
            # name              = str(d.get("name", "S0")),
            # orca              = bool(d.get("orca", False)),
            avoidance         = str(d.get("avoidance","none")),
            reservation       = bool(d.get("reservation", False)),
            assignment        = str(d.get("assignment", "fifo")),
            congestion_weight = float(d.get("congestion_weight", 0.0)),
        )


@dataclass
class AvoidanceConfigDef:
    tau:             float = 0.8
    neighbor_dist:   float = 3.0
    max_neighbors:   int   = 10
    safety_buffer:   float = 0.05
    min_speed:       float = 0.15
    stall_threshold: float = 1.0
    stall_perturb:   float = 0.05

    @classmethod
    def fromDict(cls, d: dict) -> "AvoidanceConfigDef":
        return cls(
            tau             = float(d.get("tau",             0.8)),
            neighbor_dist   = float(d.get("neighbor_dist",   3.0)),
            max_neighbors   = int(d.get("max_neighbors",     10)),
            safety_buffer   = float(d.get("safety_buffer",   0.05)),
            min_speed       = float(d.get("min_speed",       0.15)),
            stall_threshold = float(d.get("stall_threshold", 1.0)),
            stall_perturb   = float(d.get("stall_perturb",   0.05)),
        )


@dataclass
class FlowFieldConfigDef:
    dt_plan:                  float = 0.2
    goal_reach_dist:          float = 0.3
    congestion_weight:        float = 0.0    # 0 = off; 8.0 for S1
    congestion_decay:         float = 0.90
    congestion_incr:          float = 0.20
    stationary_threshold:     int   = 45
    corridor_arbitration:     bool  = False  # enable only for S1
    field_recompute_interval: int   = 20     # frames between full field recomputes
    replan_cooldown_frames:   int   = 20     # min frames between replans per agent

    @classmethod
    def fromDict(cls, d: dict) -> "FlowFieldConfigDef":
        return cls(
            dt_plan                  = float(d.get("dt_plan",                  0.2)),
            goal_reach_dist          = float(d.get("goal_reach_dist",          0.3)),
            congestion_weight        = float(d.get("congestion_weight",        0.0)),
            congestion_decay         = float(d.get("congestion_decay",         0.90)),
            congestion_incr          = float(d.get("congestion_incr",          0.20)),
            stationary_threshold     = int(d.get("stationary_threshold",       45)),
            corridor_arbitration     = bool(d.get("corridor_arbitration",      False)),
            field_recompute_interval = int(d.get("field_recompute_interval",   10)),
            replan_cooldown_frames   = int(d.get("replan_cooldown_frames",     10)),
        )


@dataclass
class MetricsDef:
    output_dir:                  str   = "results/"
    tick_csv:                    bool  = True
    event_csv:                   bool  = True
    summary_json:                bool  = True
    collision_radius_multiplier: float = 2.0
    gridlock_threshold_sec:      float = 10.0

    @classmethod
    def fromDict(cls, d: dict) -> "MetricsDef":
        return cls(
            output_dir                  = str(d.get("output_dir", "results/")),
            tick_csv                    = bool(d.get("tick_csv", True)),
            event_csv                   = bool(d.get("event_csv", True)),
            summary_json                = bool(d.get("summary_json", True)),
            collision_radius_multiplier = float(d.get("collision_radius_multiplier", 2.0)),
            gridlock_threshold_sec      = float(d.get("gridlock_threshold_sec", 10.0)),
        )


# ─────────────────────────────────────────────────────────
#  Top-level config
# ─────────────────────────────────────────────────────────

class ScenarioConfig:
    """
    Loads and validates a scenario YAML.  All fields are typed;
    missing keys use sensible defaults so partial configs are fine.

    Parameters
    ----------
    data : dict
        Raw parsed YAML dict.  Usually obtained via fromFile().
    """

    def __init__(self, data: dict):
        self.scenario:          ScenarioDef        = ScenarioDef.fromDict(data.get("scenario", {}))
        self.map:               MapDef             = MapDef.fromDict(data.get("map", {}))
        self.agents:            AgentsDef          = AgentsDef.fromDict(data.get("agents", {}))
        self.orders:            OrdersDef          = OrdersDef.fromDict(data.get("orders", {}))
        self.battery:           BatteryDef         = BatteryDef.fromDict(data.get("battery", {}))
        self.policy:            PolicyDef          = PolicyDef.fromDict(data.get("policy", {}))
        self.avoidance_config:  AvoidanceConfigDef = AvoidanceConfigDef.fromDict(data.get("avoidance_config", {}))
        self.flowfield_config:  FlowFieldConfigDef = FlowFieldConfigDef.fromDict(data.get("flowfield", {}))
        self.metrics:           MetricsDef         = MetricsDef.fromDict(data.get("metrics", {}))

        raw_stations = data.get("stations", [])
        self.stations: List[StationDef] = [
            StationDef.fromDict(s) for s in raw_stations
        ]

        self._validate()

    # ─────────────────────────────────────────────────────
    #  Construction helpers
    # ─────────────────────────────────────────────────────

    @classmethod
    def fromFile(cls, path: str) -> "ScenarioConfig":
        """Load a scenario YAML from disk."""
        with open(path, "r") as f:
            data = yaml.safe_load(f)
        if data is None:
            raise ValueError(f"Empty or invalid YAML: {path}")
        return cls(data)

    @classmethod
    def fromDict(cls, data: dict) -> "ScenarioConfig":
        """Build directly from a dict (useful in tests)."""
        return cls(data)

    # ─────────────────────────────────────────────────────
    #  Validation
    # ─────────────────────────────────────────────────────

    def _validate(self):
        # Station IDs must be unique
        ids = [s.station_id for s in self.stations]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate station IDs: {ids}")

        # pickup_stations and dropoff_stations must reference existing IDs
        existing = set(ids)
        for sid in self.orders.pickup_stations:
            if sid not in existing:
                raise ValueError(
                    f"orders.pickup_stations references unknown station {sid}")
        for sid in self.orders.dropoff_stations:
            if sid not in existing:
                raise ValueError(
                    f"orders.dropoff_stations references unknown station {sid}")

        # spawn_mode validation
        valid_modes = {"fixed", "at_chargers", "random"}
        if self.agents.spawn_mode not in valid_modes:
            raise ValueError(
                f"agents.spawn_mode '{self.agents.spawn_mode}' not in {valid_modes}")

        # order mode validation
        valid_order_modes = {"poisson", "fixed_interval", "burst", "bursty_poisson"}
        if self.orders.mode not in valid_order_modes:
            raise ValueError(
                f"orders.mode '{self.orders.mode}' not in {valid_order_modes}")

    # ─────────────────────────────────────────────────────
    #  Convenience queries
    # ─────────────────────────────────────────────────────

    def getStationsByType(self, station_type: str) -> List[StationDef]:
        t = station_type.upper()
        return [s for s in self.stations if s.station_type == t]

    def getPickupStations(self)  -> List[StationDef]:
        return self.getStationsByType(StationType.PICKUP)

    def getDropoffStations(self) -> List[StationDef]:
        return self.getStationsByType(StationType.DROPOFF)

    def getChargerStations(self) -> List[StationDef]:
        return self.getStationsByType(StationType.CHARGER)

    def getSpawnStations(self)   -> List[StationDef]:
        return self.getStationsByType(StationType.SPAWN)

    # ─────────────────────────────────────────────────────
    #  Debug
    # ─────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return (
            f"ScenarioConfig("
            f"name='{self.scenario.name}', "
            f"seed={self.scenario.seed}, "
            f"stations={len(self.stations)}, "
            f"agents={self.agents.count}, "
            f"order_rate={self.orders.rate}/hr, "
            f"policy={self.policy.avoidance})"
        )
