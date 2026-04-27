"""
AgentSpawner  –  places N agents on the grid at simulation startup.

Pure Python class (no ROS2 dependency).

Spawn modes (set in ScenarioConfig → agents.spawn_mode)
────────────────────────────────────────────────────────
  "fixed"       – use the explicit list in agents.spawn_positions [(cx,cy),...]
                  Deterministic, best for reproducibility.

  "at_chargers" – distribute agents across charger stations round-robin.
                  If count > charger capacity, nearby free cells are found via
                  BFS so robots never stack on the same world position.
                  Deterministic given the registry order.

  "random"      – pick N free cells using seeded random.
                  Seed comes from scenario.seed so runs are reproducible.

Usage
─────
    spawner = AgentSpawner(config, stationRegistry)
    agent_ids = spawner.spawnAll(world, missionManager, grid)
    # returns list of immediately spawned agent IDs

    # In tick loop (for deferred spawns):
    if spawner.hasPending():
        spawner.tickSpawn(world, missionManager, grid, current_t)
"""

from __future__ import annotations

import math
import random
from collections import deque
from typing import List, Optional, Tuple

from ScenarioConfig import ScenarioConfig
from StationRegistry import StationRegistry

# Extra clearance beyond sum of radii required between spawn positions.
_MIN_SEP_MARGIN = 0.1   # metres


class AgentSpawner:

    def __init__(self, config: ScenarioConfig, registry: StationRegistry):
        self._cfg      = config
        self._registry = registry
        self._log      = print

        # Agents that could not be placed at startup — retried each tick.
        self._pending_agents: List[Tuple[int, int, int]] = []  # (agent_id, target_cx, target_cy)

    # ═════════════════════════════════════════════════════
    #  Public API
    # ═════════════════════════════════════════════════════

    def hasPending(self) -> bool:
        """True if some agents are still waiting for a free spawn slot."""
        return bool(self._pending_agents)

    def spawnAll(self, world, missionManager, grid) -> List[int]:
        """
        Spawn all agents, deconflicting positions so no two robots start
        closer than (2 * radius + 0.1 m) in world space.

        Returns the list of agent IDs spawned immediately.  Agents that
        could not be placed are queued; call tickSpawn() each tick to drain.
        """
        agents_cfg = self._cfg.agents
        radius     = agents_cfg.radius

        raw_positions          = self._resolvePositions(grid)
        placed, pending        = self._deconflict(raw_positions, grid, radius)

        spawned: List[int] = []
        for agent_idx, cx, cy in placed:
            ok = missionManager.spawnAgent(
                world    = world,
                agentId  = agent_idx,
                cx       = cx,
                cy       = cy,
                grid     = grid,
                maxSpeed = agents_cfg.max_speed,
                maxAccel = agents_cfg.max_accel,
                radius   = radius,
            )
            if ok:
                spawned.append(agent_idx)
                self._log(f"[Spawner] Agent {agent_idx} spawned at ({cx},{cy})")
            else:
                self._log(f"[Spawner] WARNING: agent {agent_idx} failed to spawn at ({cx},{cy})")
                self._pending_agents.append((agent_idx, cx, cy))

        for agent_idx, cx, cy in pending:
            self._log(
                f"[Spawner] QUEUED: agent {agent_idx} — no valid cell near "
                f"({cx},{cy}), will retry each tick"
            )
            self._pending_agents.append((agent_idx, cx, cy))

        self._log(
            f"[Spawner] {len(spawned)}/{agents_cfg.count} agents spawned immediately "
            f"(mode={agents_cfg.spawn_mode}, queued={len(self._pending_agents)})"
        )

        # Startup overlap assertion — confirms the deconfliction worked.
        self._assertNoOverlap(world, radius)

        return spawned

    def tickSpawn(self, world, missionManager, grid, t: float) -> List[int]:
        """
        Retry queued agents each tick.  Call from WorldNode._onTick when
        hasPending() is True.  Returns newly spawned agent IDs.
        """
        if not self._pending_agents:
            return []

        agents_cfg = self._cfg.agents
        radius     = agents_cfg.radius
        min_sep    = 2.0 * radius + _MIN_SEP_MARGIN

        # Collect world positions of already-live agents.
        occupied_world: List[Tuple[float, float]] = []

        def _collect(agent):
            p = agent.getPose()
            occupied_world.append((p.x, p.y))

        world.forEachAgent(_collect)

        newly_spawned: List[int]             = []
        still_pending: List[Tuple[int,int,int]] = []

        for (agent_idx, target_cx, target_cy) in self._pending_agents:
            cell_coords = self._findFreeCellNear(
                target_cx, target_cy, occupied_world, min_sep, grid
            )
            if cell_coords is None:
                still_pending.append((agent_idx, target_cx, target_cy))
                continue

            cx, cy = cell_coords
            ok = missionManager.spawnAgent(
                world    = world,
                agentId  = agent_idx,
                cx       = cx,
                cy       = cy,
                grid     = grid,
                maxSpeed = agents_cfg.max_speed,
                maxAccel = agents_cfg.max_accel,
                radius   = radius,
            )
            if ok:
                newly_spawned.append(agent_idx)
                wx, wy = grid.cellToWorld(grid.data[cy][cx])
                occupied_world.append((wx, wy))
                self._log(f"[Spawner] Deferred agent {agent_idx} spawned at ({cx},{cy}) t={t:.1f}")
            else:
                still_pending.append((agent_idx, target_cx, target_cy))

        self._pending_agents = still_pending
        return newly_spawned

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
        """Use explicit positions from config.  Pad with (0,0) if too few."""
        positions = list(self._cfg.agents.spawn_positions)
        if len(positions) < count:
            self._log(
                f"[Spawner] WARNING: spawn_positions has {len(positions)} entries "
                f"but count={count}. Extra agents will attempt (0,0)."
            )
            positions += [(0, 0)] * (count - len(positions))
        return positions[:count]

    def _atChargers(self, count: int) -> List[Tuple[int, int]]:
        """
        Distribute agents across charger stations round-robin.
        Returns the raw charger cells (possibly duplicated) — _deconflict will
        spread overlapping robots to distinct adjacent cells.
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
        """Pick count free cells using seeded RNG."""
        rng = random.Random(self._cfg.scenario.seed)

        free: List[Tuple[int, int]] = []
        for cy in range(grid.height):
            for cx in range(grid.width):
                if grid.isFree(grid.data[cy][cx]):
                    free.append((cx, cy))

        if not free:
            self._log("[Spawner] WARNING: no free cells found for random spawn")
            return [(0, 0)] * count

        if count > len(free):
            self._log(
                f"[Spawner] WARNING: count={count} > free cells={len(free)}, "
                f"positions will repeat"
            )
            return [free[rng.randrange(len(free))] for _ in range(count)]

        return rng.sample(free, count)

    # ═════════════════════════════════════════════════════
    #  Deconfliction — minimum world-space separation
    # ═════════════════════════════════════════════════════

    def _deconflict(
        self,
        positions: List[Tuple[int, int]],
        grid,
        radius: float,
    ) -> Tuple[List[Tuple[int, int, int]], List[Tuple[int, int, int]]]:
        """
        For each raw position, find the nearest free grid cell whose world
        coordinate is at least (2*radius + 0.1 m) from every already-placed
        robot.

        Returns:
            placed  – list of (agent_idx, cx, cy) ready to spawn
            pending – list of (agent_idx, target_cx, target_cy) that couldn't be placed
        """
        min_sep         = 2.0 * radius + _MIN_SEP_MARGIN
        occupied_world: List[Tuple[float, float]] = []
        placed:  List[Tuple[int, int, int]] = []
        pending: List[Tuple[int, int, int]] = []

        for agent_idx, (cx, cy) in enumerate(positions):
            cell_coords = self._findFreeCellNear(cx, cy, occupied_world, min_sep, grid)
            if cell_coords is not None:
                fcx, fcy = cell_coords
                wx, wy   = grid.cellToWorld(grid.data[fcy][fcx])
                occupied_world.append((wx, wy))
                placed.append((agent_idx, fcx, fcy))
            else:
                self._log(
                    f"[Spawner] WARNING: no deconflict cell for agent {agent_idx} "
                    f"near ({cx},{cy}) — queuing"
                )
                pending.append((agent_idx, cx, cy))

        return placed, pending

    def _findFreeCellNear(
        self,
        cx: int,
        cy: int,
        occupied_world: List[Tuple[float, float]],
        min_sep: float,
        grid,
        search_limit: int = 500,
    ) -> Optional[Tuple[int, int]]:
        """
        BFS outward from (cx, cy) to find the nearest free cell whose world
        position is at least min_sep from every entry in occupied_world.
        Returns (cx, cy) of the found cell, or None if the search limit is hit.
        """
        if not grid.inBounds(cx, cy):
            return None

        visited: set = {(cx, cy)}
        q: deque = deque([(cx, cy)])

        while q:
            x, y = q.popleft()

            if grid.inBounds(x, y) and grid.isFree(grid.data[y][x]):
                wx, wy = grid.cellToWorld(grid.data[y][x])
                if all(
                    math.hypot(wx - ox, wy - oy) >= min_sep
                    for ox, oy in occupied_world
                ):
                    return (x, y)

            if len(visited) >= search_limit:
                break

            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1),
                           (-1, -1), (-1, 1), (1, -1), (1, 1)]:
                nx, ny = x + dx, y + dy
                if (nx, ny) not in visited and grid.inBounds(nx, ny):
                    visited.add((nx, ny))
                    q.append((nx, ny))

        return None

    # ═════════════════════════════════════════════════════
    #  Startup overlap assertion
    # ═════════════════════════════════════════════════════

    def _assertNoOverlap(self, world, radius: float) -> None:
        """
        Verify that no two spawned agents start closer than 2*radius.
        Logs a warning for every violating pair so the spawn fix can be confirmed.
        """
        agents_info: List[Tuple[int, float, float]] = []

        def _collect(agent):
            p = agent.getPose()
            agents_info.append((agent.getAgentId(), p.x, p.y))

        world.forEachAgent(_collect)

        min_sep    = 2.0 * radius
        any_overlap = False
        for i, (id_a, ax, ay) in enumerate(agents_info):
            for id_b, bx, by in agents_info[i + 1:]:
                dist = math.hypot(ax - bx, ay - by)
                if dist < min_sep:
                    self._log(
                        f"[Spawner] SPAWN OVERLAP: agents {id_a} and {id_b} "
                        f"dist={dist:.4f}m min_required={min_sep:.4f}m "
                        f"pos_a=({ax:.3f},{ay:.3f}) pos_b=({bx:.3f},{by:.3f})"
                    )
                    any_overlap = True

        if not any_overlap:
            self._log(
                f"[Spawner] Spawn check OK — {len(agents_info)} agents, "
                f"no overlaps (min_sep={min_sep:.3f}m)"
            )
