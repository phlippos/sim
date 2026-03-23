"""
AgentSpawner  –  places N agents on the grid at simulation startup.

Pure Python class (no ROS2 dependency).

Spawn modes (set in ScenarioConfig → agents.spawn_mode)
────────────────────────────────────────────────────────
  "fixed"       – use the explicit list in agents.spawn_positions [(cx,cy),...]
                  Deterministic, best for reproducibility.

  "at_chargers" – distribute agents across charger stations round-robin.
                  If count > charger capacity, agents stack on the same cell.
                  Deterministic given the registry order.

  "random"      – pick N free cells using seeded random.
                  Seed comes from scenario.seed so runs are reproducible.

Usage
─────
    spawner = AgentSpawner(config, stationRegistry)
    agent_ids = spawner.spawnAll(world, missionManager, grid)
    # returns list of successfully spawned agent IDs
"""

from __future__ import annotations

import random
from typing import List, Tuple

from ScenarioConfig import ScenarioConfig
from StationRegistry import StationRegistry


class AgentSpawner:

    def __init__(self, config: ScenarioConfig, registry: StationRegistry):
        self._cfg      = config
        self._registry = registry
        self._log      = print

    # ═════════════════════════════════════════════════════
    #  Public API
    # ═════════════════════════════════════════════════════

    def spawnAll(self, world, missionManager, grid) -> List[int]:
        """
        Spawn all agents as specified in the config.

        Returns the list of agent IDs that were successfully spawned.
        Logs a warning for each agent that could not be placed.
        """
        positions = self._resolvePositions(grid)
        agents_cfg = self._cfg.agents

        spawned: List[int] = []
        for i, (cx, cy) in enumerate(positions):
            ok = missionManager.spawnAgent(
                world    = world,
                agentId  = i,
                cx       = cx,
                cy       = cy,
                grid     = grid,
                maxSpeed = agents_cfg.max_speed,
                maxAccel = agents_cfg.max_accel,
                radius   = agents_cfg.radius,
            )
            if ok:
                spawned.append(i)
                self._log(f"[Spawner] Agent {i} spawned at ({cx},{cy})")
            else:
                self._log(f"[Spawner] WARNING: agent {i} failed to spawn at ({cx},{cy})")

        self._log(f"[Spawner] {len(spawned)}/{agents_cfg.count} agents spawned "
                  f"(mode={agents_cfg.spawn_mode})")
        return spawned

    # ═════════════════════════════════════════════════════
    #  Position resolution
    # ═════════════════════════════════════════════════════

    def _resolvePositions(self, grid) -> List[Tuple[int, int]]:
        mode  = self._cfg.agents.spawn_mode
        count = self._cfg.agents.count

        if mode == "fixed":
            return self._fixed(count)
        elif mode == "at_chargers":
            return self._atChargers(count)
        elif mode == "random":
            return self._random(count, grid)
        else:
            raise ValueError(f"[Spawner] Unknown spawn_mode '{mode}'")

    def _fixed(self, count: int) -> List[Tuple[int, int]]:
        """Use explicit positions from config. Pad with (0,0) if too few."""
        positions = list(self._cfg.agents.spawn_positions)
        if len(positions) < count:
            self._log(f"[Spawner] WARNING: spawn_positions has {len(positions)} entries "
                      f"but count={count}. Extra agents will attempt (0,0).")
            positions += [(0, 0)] * (count - len(positions))
        return positions[:count]

    def _atChargers(self, count: int) -> List[Tuple[int, int]]:
        """
        Distribute agents across charger stations round-robin.
        Deterministic — order follows station_id sorting.
        """
        chargers = sorted(
            self._registry.getChargerStations(),
            key=lambda s: s.station_id
        )
        if not chargers:
            self._log("[Spawner] WARNING: no charger stations — falling back to (1,1)")
            return [(1, 1)] * count

        positions: List[Tuple[int, int]] = []
        for i in range(count):
            station = chargers[i % len(chargers)]
            positions.append((station.cx, station.cy))
        return positions

    def _random(self, count: int, grid) -> List[Tuple[int, int]]:
        """
        Pick count distinct free cells using seeded RNG.
        Falls back to re-using cells if the map has fewer free cells than count.
        """
        rng = random.Random(self._cfg.scenario.seed)

        # Collect all free cells
        free: List[Tuple[int, int]] = []
        for cy in range(grid.height):
            for cx in range(grid.width):
                cell = grid.data[cy][cx]
                if grid.isFree(cell):
                    free.append((cx, cy))

        if not free:
            self._log("[Spawner] WARNING: no free cells found for random spawn")
            return [(0, 0)] * count

        if count > len(free):
            self._log(f"[Spawner] WARNING: count={count} > free cells={len(free)}, "
                      f"positions will repeat")
            # sample with replacement
            return [free[rng.randrange(len(free))] for _ in range(count)]

        return rng.sample(free, count)
