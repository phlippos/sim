"""
Tests for ReplanManager and ReplanCircuitBreaker.

All tests are pure-Python — no ROS 2 spin required.
ReplanManager receives callables so we can stub replan/release easily.
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from WarehouseRouter.replan_manager import ReplanCircuitBreaker, ReplanManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_grid_cell(x: int, y: int):
    """Minimal GridCell-like object for testing without ROS 2 message types."""
    class _Cell:
        pass
    c = _Cell()
    c.x = x
    c.y = y
    return c


def _make_map_change(type_: int, cx: int, cy: int):
    class _MapChange:
        BLOCKED = 0
        UNBLOCKED = 1
    m = _MapChange()
    m.type = type_
    m.cell = _make_grid_cell(cx, cy)
    return m


class _FakeLogger:
    def __init__(self):
        self.warns = []
        self.infos = []

    def warn(self, msg):
        self.warns.append(msg)

    def info(self, msg):
        self.infos.append(msg)


# ---------------------------------------------------------------------------
# ReplanCircuitBreaker tests
# ---------------------------------------------------------------------------

def test_circuit_breaker_allows_within_burst():
    cb = ReplanCircuitBreaker(burst_limit=3, window_s=5.0, cooldown_s=10.0)
    assert cb.allow('agent_0') is True
    cb.record('agent_0', True)
    assert cb.allow('agent_0') is True
    cb.record('agent_0', True)
    assert cb.allow('agent_0') is True
    cb.record('agent_0', True)
    # 4th within window → OPEN
    assert cb.allow('agent_0') is False


def test_circuit_breaker_opens_after_burst():
    cb = ReplanCircuitBreaker(burst_limit=3, window_s=60.0, cooldown_s=10.0)
    for _ in range(3):
        assert cb.allow('agent_0') is True
        cb.record('agent_0', True)
    assert cb.state('agent_0') == 'CLOSED'
    # One more exceeds burst_limit
    assert cb.allow('agent_0') is False
    assert cb.state('agent_0') == 'OPEN'


def test_circuit_breaker_half_open_after_cooldown():
    cb = ReplanCircuitBreaker(burst_limit=1, window_s=60.0, cooldown_s=0.05)
    cb.allow('agent_0')
    cb.record('agent_0', True)
    # Trigger OPEN
    assert cb.allow('agent_0') is False
    assert cb.state('agent_0') == 'OPEN'
    # Wait cooldown
    time.sleep(0.1)
    assert cb.allow('agent_0') is True
    assert cb.state('agent_0') == 'HALF-OPEN'


def test_circuit_breaker_closed_after_successful_probe():
    cb = ReplanCircuitBreaker(burst_limit=1, window_s=60.0, cooldown_s=0.05)
    cb.allow('agent_0')
    cb.record('agent_0', True)
    cb.allow('agent_0')  # opens
    time.sleep(0.1)
    cb.allow('agent_0')  # HALF-OPEN probe
    cb.record('agent_0', True)  # success → CLOSED
    assert cb.state('agent_0') == 'CLOSED'


def test_circuit_breaker_stays_open_after_failed_probe():
    cb = ReplanCircuitBreaker(burst_limit=1, window_s=60.0, cooldown_s=0.05)
    cb.allow('agent_0')
    cb.record('agent_0', True)
    cb.allow('agent_0')  # opens
    time.sleep(0.1)
    cb.allow('agent_0')  # HALF-OPEN probe
    cb.record('agent_0', False)  # fail → back to OPEN
    assert cb.state('agent_0') == 'OPEN'


# ---------------------------------------------------------------------------
# ReplanManager: on_map_change with BLOCKED cell
# ---------------------------------------------------------------------------

def test_replan_triggered_for_affected_agent():
    called = []

    def replan_fn(agent_id):
        called.append(agent_id)
        return True

    released = []

    def release_fn(agent_id):
        released.append(agent_id)

    cell_paths = {
        'agent_0': [_make_grid_cell(3, 4), _make_grid_cell(4, 4)],
    }
    mgr = ReplanManager(
        replan_fn=replan_fn,
        release_fn=release_fn,
        active_cell_paths=cell_paths,
        agent_poses={'agent_0': (4.0, 4.0)},
        agent_goals={'agent_0': (6, 4)},
        logger=_FakeLogger(),
    )

    msg = _make_map_change(_make_map_change.BLOCKED if hasattr(_make_map_change, 'BLOCKED') else 0, 3, 4)
    mgr.on_map_change(msg)

    assert 'agent_0' in called
    assert 'agent_0' in released


def test_unblocked_cell_no_replan():
    called = []

    def replan_fn(agent_id):
        called.append(agent_id)
        return True

    cell_paths = {
        'agent_0': [_make_grid_cell(3, 4)],
    }
    mgr = ReplanManager(
        replan_fn=replan_fn,
        release_fn=lambda _: None,
        active_cell_paths=cell_paths,
        agent_poses={},
        agent_goals={},
        logger=_FakeLogger(),
    )

    # type=UNBLOCKED (1) → should not trigger
    msg = _make_map_change(1, 3, 4)
    mgr.on_map_change(msg)
    assert called == []


def test_non_intersecting_cell_no_replan():
    called = []

    def replan_fn(agent_id):
        called.append(agent_id)
        return True

    cell_paths = {
        'agent_0': [_make_grid_cell(10, 10)],
    }
    mgr = ReplanManager(
        replan_fn=replan_fn,
        release_fn=lambda _: None,
        active_cell_paths=cell_paths,
        agent_poses={},
        agent_goals={},
        logger=_FakeLogger(),
    )

    msg = _make_map_change(0, 3, 4)  # cell not on path
    mgr.on_map_change(msg)
    assert called == []


def test_circuit_breaker_opens_on_burst_via_map_changes():
    """4 MapChange events in quick succession → 4th replan rejected."""
    called = []
    log = _FakeLogger()

    def replan_fn(agent_id):
        called.append(agent_id)
        return True

    cell_paths = {
        'agent_0': [_make_grid_cell(5, 5)],
    }
    mgr = ReplanManager(
        replan_fn=replan_fn,
        release_fn=lambda _: None,
        active_cell_paths=cell_paths,
        agent_poses={},
        agent_goals={},
        logger=log,
        burst_limit=3,
        window_s=60.0,
        cooldown_s=10.0,
    )

    msg = _make_map_change(0, 5, 5)
    for _ in range(4):
        mgr.on_map_change(msg)

    # First 3 succeed, 4th is rejected by circuit breaker
    assert len(called) == 3
    assert any('circuit OPEN' in w for w in log.warns)


def test_replan_under_500ms():
    """Replan function completing in ~50ms must finish under 500ms total."""
    import time as _time

    def slow_replan(agent_id):
        _time.sleep(0.05)  # 50 ms
        return True

    cell_paths = {'agent_0': [_make_grid_cell(2, 2)]}
    mgr = ReplanManager(
        replan_fn=slow_replan,
        release_fn=lambda _: None,
        active_cell_paths=cell_paths,
        agent_poses={},
        agent_goals={},
        logger=_FakeLogger(),
    )

    t0 = _time.monotonic()
    msg = _make_map_change(0, 2, 2)
    mgr.on_map_change(msg)
    elapsed_ms = (_time.monotonic() - t0) * 1000.0
    assert elapsed_ms < 500.0, f'Replan took {elapsed_ms:.1f}ms, expected < 500ms'
