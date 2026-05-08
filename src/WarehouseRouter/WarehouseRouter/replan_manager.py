"""
ReplanManager — reacts to MapChange events and triggers replanning for
agents whose active path crosses a newly blocked cell.

Includes a pure-Python per-agent circuit breaker with no external deps.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Callable, Dict, List, Optional, Tuple


class ReplanCircuitBreaker:
    """
    Per-agent token-bucket circuit breaker.

    States:
      CLOSED    — normal, replans allowed
      OPEN      — burst limit exceeded, replans rejected during cooldown
      HALF-OPEN — cooldown elapsed, one probe replan allowed

    Transitions:
      CLOSED    → OPEN       : replan_count > burst_limit in window_s
      OPEN      → HALF-OPEN  : cooldown_s elapsed since last opening
      HALF-OPEN → CLOSED     : probe succeeds
      HALF-OPEN → OPEN       : probe fails
    """

    def __init__(
        self,
        burst_limit: int = 3,
        window_s: float = 5.0,
        cooldown_s: float = 10.0,
    ):
        self._state: Dict[str, str] = {}
        self._counts: Dict[str, deque] = {}
        self._last_open: Dict[str, float] = {}
        self._burst_limit = burst_limit
        self._window_s = window_s
        self._cooldown_s = cooldown_s

    def allow(self, agent_id: str) -> bool:
        now = time.monotonic()
        state = self._state.get(agent_id, 'CLOSED')

        if state == 'OPEN':
            if now - self._last_open.get(agent_id, 0.0) >= self._cooldown_s:
                self._state[agent_id] = 'HALF-OPEN'
                return True
            return False

        if state == 'HALF-OPEN':
            return True

        # CLOSED: check burst window
        q = self._counts.setdefault(agent_id, deque())
        while q and now - q[0] > self._window_s:
            q.popleft()
        if len(q) >= self._burst_limit:
            self._state[agent_id] = 'OPEN'
            self._last_open[agent_id] = now
            return False
        return True

    def record(self, agent_id: str, success: bool) -> None:
        now = time.monotonic()
        state = self._state.get(agent_id, 'CLOSED')
        if state == 'HALF-OPEN':
            self._state[agent_id] = 'CLOSED' if success else 'OPEN'
            if not success:
                self._last_open[agent_id] = now
        if success:
            self._counts.setdefault(agent_id, deque()).append(now)

    def state(self, agent_id: str) -> str:
        return self._state.get(agent_id, 'CLOSED')


class ReplanManager:
    """
    Watches /world/map_changes, finds agents whose path crosses a blocked
    cell, releases their reservations, and calls replan_fn for each.

    replan_fn  : Callable[[str], bool]   — agent_id → success
    release_fn : Callable[[str], None]   — agent_id → fire-and-forget release
    active_cell_paths : dict[str, list]  — shared ref, {agent_id: [GridCell]}
    agent_poses       : dict[str, tuple] — shared ref, {agent_id: (x, y)}
    agent_goals       : dict[str, tuple] — shared ref, {agent_id: (goal_cx, goal_cy)}
    logger            : rclpy Logger
    """

    def __init__(
        self,
        replan_fn: Callable[[str], bool],
        release_fn: Callable[[str], None],
        active_cell_paths: dict,
        agent_poses: dict,
        agent_goals: dict,
        logger,
        burst_limit: int = 3,
        window_s: float = 5.0,
        cooldown_s: float = 10.0,
    ):
        self._replan_fn = replan_fn
        self._release_fn = release_fn
        self._active_cell_paths = active_cell_paths
        self._agent_poses = agent_poses
        self._agent_goals = agent_goals
        self._logger = logger
        self._breaker = ReplanCircuitBreaker(burst_limit, window_s, cooldown_s)

    def on_map_change(self, msg) -> None:
        """Called on each MapChange message (subscribed by RouterNode)."""
        from warehouse_msgs.msg import MapChange  # local import avoids circular dep
        if msg.type != MapChange.BLOCKED:
            return

        changed_cell = (msg.cell.x, msg.cell.y)

        affected: List[str] = []
        for agent_id, path_cells in list(self._active_cell_paths.items()):
            path_set = {(c.x, c.y) for c in path_cells}
            if changed_cell in path_set:
                affected.append(agent_id)

        if not affected:
            return

        self._logger.info(
            f'[replan] MapChange BLOCKED {changed_cell} affects {affected}')

        # Release reservations first so the planner can re-book them
        for agent_id in affected:
            self._release_fn(agent_id)

        # Sort: shortest remaining path first (highest priority)
        affected.sort(key=lambda aid: self._slack(aid))

        for agent_id in affected:
            if not self._breaker.allow(agent_id):
                self._logger.warn(
                    f'[replan] circuit OPEN for {agent_id}, skipping replan')
                continue

            t_call = time.monotonic()
            success = self._replan_fn(agent_id)
            latency_ms = (time.monotonic() - t_call) * 1000.0

            self._breaker.record(agent_id, success)
            self._logger.info(
                f'[replan] agent={agent_id} success={success} '
                f'latency={latency_ms:.1f}ms '
                f'breaker={self._breaker.state(agent_id)}')

            if latency_ms > 500.0:
                self._logger.warn(
                    f'[replan] LATENCY EXCEEDED 500ms: {latency_ms:.1f}ms '
                    f'for agent={agent_id}')

    def _slack(self, agent_id: str) -> float:
        """Proxy for urgency: shorter remaining path → higher priority."""
        path = self._active_cell_paths.get(agent_id)
        if path is None:
            return 999.0
        return float(len(path))
