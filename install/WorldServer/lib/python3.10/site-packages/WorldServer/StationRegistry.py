"""
StationRegistry  –  manages all named stations (PICKUP, DROPOFF, CHARGER, SPAWN)
and bridges them to FlowFieldPlanner goals.

Pure Python class (no ROS2 dependency).

Key contract
────────────
  station_id == goal_id in FlowFieldPlanner.

  When registerGoals(flowField) is called, every PICKUP / DROPOFF / CHARGER
  station is registered as a goal in the flow field planner using its
  station_id as the goal_id.  This means MissionManager can pass
  station_id directly as pickup_goal / dropoff_goal to createOrder()
  without any translation layer.

Usage
─────
    registry = StationRegistry()
    registry.loadFromConfig(scenarioConfig)   # preferred
    # — or add manually —
    registry.addStation(0, "PICKUP",  cx=8, cy=2, capacity=3, service_time=2.0)
    registry.addStation(1, "DROPOFF", cx=1, cy=2, capacity=3, service_time=1.0)

    registry.registerGoals(flowFieldPlanner)  # call once after map is loaded

    nearest = registry.getNearestCharger(cx=4, cy=4)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ScenarioConfig import ScenarioConfig, StationDef, StationType


# ─────────────────────────────────────────────────────────
#  Station
# ─────────────────────────────────────────────────────────

@dataclass
class Station:
    """
    One station on the warehouse floor.

    station_id    : unique int, also used as goal_id in FlowFieldPlanner
    station_type  : StationType constant (PICKUP | DROPOFF | CHARGER | SPAWN)
    cx, cy        : grid cell coordinates
    queue_capacity: max agents that can wait + be served simultaneously
    service_time  : seconds to load / unload / charge per agent (0 = instant)
    current_queue : ordered list of agent_ids currently queued / being served
    """
    station_id:     int
    station_type:   str
    cx:             int
    cy:             int
    queue_capacity: int         = 3
    service_time:   float       = 1.0
    current_queue:  List[int]   = field(default_factory=list)

    @classmethod
    def fromDef(cls, d: StationDef) -> "Station":
        return cls(
            station_id     = d.station_id,
            station_type   = d.station_type,
            cx             = d.cx,
            cy             = d.cy,
            queue_capacity = d.queue_capacity,
            service_time   = d.service_time,
        )

    # ── Queue helpers ──────────────────────────────────────

    def isFull(self) -> bool:
        return len(self.current_queue) >= self.queue_capacity

    def joinQueue(self, agent_id: int) -> bool:
        """Add agent to queue. Returns False if full or already present."""
        if self.isFull():
            return False
        if agent_id in self.current_queue:
            return False
        self.current_queue.append(agent_id)
        return True

    def leaveQueue(self, agent_id: int) -> bool:
        """Remove agent from queue. Returns False if not present."""
        try:
            self.current_queue.remove(agent_id)
            return True
        except ValueError:
            return False

    def queueLength(self) -> int:
        return len(self.current_queue)

    def __repr__(self) -> str:
        return (f"Station(id={self.station_id}, type={self.station_type}, "
                f"cell=({self.cx},{self.cy}), "
                f"queue={len(self.current_queue)}/{self.queue_capacity})")


# ─────────────────────────────────────────────────────────
#  StationRegistry
# ─────────────────────────────────────────────────────────

class StationRegistry:
    """
    Central lookup table for all warehouse stations.

    station_id is the single key used throughout the system.
    Because station_id == goal_id in FlowFieldPlanner, there is no
    translation needed between the mission layer and the planner.
    """

    def __init__(self):
        # station_id → Station
        self._stations: Dict[int, Station] = {}
        self._log = print

    # ═════════════════════════════════════════════════════
    #  Construction
    # ═════════════════════════════════════════════════════

    def loadFromConfig(self, config: ScenarioConfig) -> None:
        """
        Populate the registry from a ScenarioConfig.
        Clears any previously registered stations.
        """
        self._stations.clear()
        for sdef in config.stations:
            station = Station.fromDef(sdef)
            self._stations[station.station_id] = station
            self._log(f"[Registry] Added {station}")

    def addStation(
        self,
        station_id:     int,
        station_type:   str,
        cx:             int,
        cy:             int,
        queue_capacity: int   = 3,
        service_time:   float = 1.0,
    ) -> Station:
        """
        Manually add a station (useful in tests or when not using YAML).
        Overwrites any existing station with the same ID.
        """
        t = StationType.validate(station_type)
        station = Station(
            station_id     = station_id,
            station_type   = t,
            cx             = cx,
            cy             = cy,
            queue_capacity = queue_capacity,
            service_time   = service_time,
        )
        self._stations[station_id] = station
        self._log(f"[Registry] Added {station}")
        return station

    # ═════════════════════════════════════════════════════
    #  FlowFieldPlanner integration
    # ═════════════════════════════════════════════════════

    def registerGoals(self, flowField) -> None:
        """
        Register all PICKUP, DROPOFF, and CHARGER stations as goals in
        FlowFieldPlanner.  Call once after the grid is loaded.

        SPAWN stations are not registered as goals — they are only
        used for agent placement at startup.

        Uses station_id directly as goal_id so the mission layer can
        pass station IDs straight to createOrder() and assignGoalToAgent().
        """
        non_goal_types = {StationType.SPAWN}
        count = 0
        for sid, station in sorted(self._stations.items()):
            if station.station_type in non_goal_types:
                continue
            flowField.addGoal(goalId=station.station_id,
                              cx=station.cx, cy=station.cy)
            count += 1
            self._log(f"[Registry] Registered goal {station.station_id} "
                      f"→ ({station.cx},{station.cy}) [{station.station_type}]")
        self._log(f"[Registry] {count} goals registered in FlowFieldPlanner")

    # ═════════════════════════════════════════════════════
    #  Lookups
    # ═════════════════════════════════════════════════════

    def getStation(self, station_id: int) -> Optional[Station]:
        return self._stations.get(station_id)

    def getStationsByType(self, station_type: str) -> List[Station]:
        t = station_type.upper()
        return [s for s in self._stations.values() if s.station_type == t]

    def getPickupStations(self)  -> List[Station]:
        return self.getStationsByType(StationType.PICKUP)

    def getDropoffStations(self) -> List[Station]:
        return self.getStationsByType(StationType.DROPOFF)

    def getChargerStations(self) -> List[Station]:
        return self.getStationsByType(StationType.CHARGER)

    def getSpawnStations(self)   -> List[Station]:
        return self.getStationsByType(StationType.SPAWN)

    def getAllStations(self) -> List[Station]:
        return list(self._stations.values())

    def hasStation(self, station_id: int) -> bool:
        return station_id in self._stations

    def getNearestCharger(self, cx: int, cy: int) -> Optional[Station]:
        """
        Return the charger station closest (Chebyshev) to cell (cx, cy).
        Returns None if no chargers are registered.
        """
        chargers = self.getChargerStations()
        if not chargers:
            return None
        return min(
            chargers,
            key=lambda s: math.hypot(s.cx - cx, s.cy - cy)
        )

    def getNearestChargerWithCapacity(self, cx: int, cy: int) -> Optional[Station]:
        """
        Return the nearest charger that still has queue capacity.
        Falls back to nearest charger regardless of capacity if all are full.
        """
        chargers = self.getChargerStations()
        if not chargers:
            return None
        available = [s for s in chargers if not s.isFull()]
        pool = available if available else chargers
        return min(pool, key=lambda s: math.hypot(s.cx - cx, s.cy - cy))

    # ═════════════════════════════════════════════════════
    #  Queue management
    # ═════════════════════════════════════════════════════

    def isStationFull(self, station_id: int) -> bool:
        station = self._stations.get(station_id)
        return station.isFull() if station else False

    def joinQueue(self, station_id: int, agent_id: int) -> bool:
        """Add agent to station queue. Returns False if full or not found."""
        station = self._stations.get(station_id)
        if station is None:
            self._log(f"[Registry] joinQueue: station {station_id} not found")
            return False
        ok = station.joinQueue(agent_id)
        if not ok:
            self._log(f"[Registry] joinQueue: station {station_id} full "
                      f"or agent {agent_id} already queued")
        return ok

    def leaveQueue(self, station_id: int, agent_id: int) -> bool:
        """Remove agent from station queue. Returns False if not present."""
        station = self._stations.get(station_id)
        if station is None:
            return False
        return station.leaveQueue(agent_id)

    # ═════════════════════════════════════════════════════
    #  Debug
    # ═════════════════════════════════════════════════════

    def __repr__(self) -> str:
        by_type: Dict[str, int] = {}
        for s in self._stations.values():
            by_type[s.station_type] = by_type.get(s.station_type, 0) + 1
        return f"StationRegistry(total={len(self._stations)}, {by_type})"

    def printSummary(self) -> None:
        print(repr(self))
        for sid in sorted(self._stations):
            print(f"  {self._stations[sid]}")
