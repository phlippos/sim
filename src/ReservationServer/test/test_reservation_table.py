"""Property tests for ReservationTable and TokenManager."""
import random

import pytest

from reservation_server.invariant_checker import InvariantChecker
from reservation_server.reservation_table import ReservationTable
from reservation_server.token_manager import TokenManager
from warehouse_msgs.msg import GridCell, ReservationConflict


def make_cell(x: int, y: int) -> GridCell:
    c = GridCell()
    c.x = x
    c.y = y
    return c


# ---------------------------------------------------------------------------
# ReservationTable tests
# ---------------------------------------------------------------------------

def test_no_double_book_random_paths():
    """After committing random paths no two agents share the same slot-key."""
    table = ReservationTable(horizon_k=20)
    checker = InvariantChecker()

    rng = random.Random(42)
    for i in range(10):
        agent_id = f'agent_{i}'
        t_start = rng.randint(0, 5)
        cells = [make_cell(rng.randint(0, 19), rng.randint(0, 19))
                 for _ in range(5)]
        table.commit(agent_id, cells, t_start)

    violations = checker.check_no_double_book(table)
    assert violations == [], f'Double booking violations: {violations}'


def test_no_swap_detected():
    """can_reserve returns EDGE conflict when second agent would swap with first."""
    table = ReservationTable(horizon_k=10)

    c1 = make_cell(1, 1)
    c2 = make_cell(1, 2)

    assert table.commit('A', [c1, c2], 0), 'Agent A commit should succeed'

    ok, conflicts = table.can_reserve('B', [c2, c1], 0)
    assert not ok, 'B should be denied (head-on swap with A)'
    conflict_types = [c.type for c in conflicts]
    assert ReservationConflict.EDGE in conflict_types, (
        f'Expected EDGE conflict, got types: {conflict_types}')


def test_horizon_bounds():
    """Slots beyond horizon_k produce OUT_OF_HORIZON conflicts."""
    horizon_k = 5
    table = ReservationTable(horizon_k=horizon_k)

    # 7 cells → indices 5 and 6 exceed horizon_k=5
    cells = [make_cell(i, 0) for i in range(7)]
    ok, conflicts = table.can_reserve('A', cells, 0)

    assert not ok, 'Should be rejected due to out-of-horizon slots'
    conflict_types = [c.type for c in conflicts]
    assert ReservationConflict.OUT_OF_HORIZON in conflict_types, (
        f'Expected OUT_OF_HORIZON conflict, got types: {conflict_types}')


def test_release_clears_slots():
    """After releasing agent A, the same cells/slots are available for agent B."""
    table = ReservationTable(horizon_k=10)

    cells = [make_cell(1, 1), make_cell(1, 2), make_cell(1, 3)]

    assert table.commit('A', cells, 0), 'A commit should succeed'
    assert table.release('A'), 'A release should succeed'

    ok, conflicts = table.can_reserve('B', cells, 0)
    assert ok, f'B should be able to reserve after A released: {conflicts}'
    assert table.commit('B', cells, 0), 'B commit should succeed'


# ---------------------------------------------------------------------------
# TokenManager tests
# ---------------------------------------------------------------------------

def test_token_fairness_cap():
    """After fairness_cap consecutive grants the token rotates to next agent."""
    cap = 3
    tm = TokenManager(fairness_cap=cap)

    # Grant cap times to A — all should succeed
    for _ in range(cap):
        assert tm.grant_token('corridor_0', 'A') is True, (
            'A should hold token within cap')

    # Put B in the queue
    assert tm.grant_token('corridor_0', 'B') is False

    # (cap+1)th request from A: should rotate to B and return False for A
    result = tm.grant_token('corridor_0', 'A')
    assert result is False, 'A should be denied on cap+1 attempt'
    assert tm.is_token_holder('corridor_0', 'B'), (
        'B should be the new token holder after rotation')


@pytest.mark.parametrize('conflict_type,setup', [
    ('node', None),
])
def test_node_conflict_second_agent(conflict_type, setup):
    """Second agent is denied a cell that the first agent already holds."""
    table = ReservationTable(horizon_k=10)

    cells_a = [make_cell(2, 2), make_cell(2, 3)]
    assert table.commit('A', cells_a, 0)

    # B tries same cells at same time
    ok, conflicts = table.can_reserve('B', cells_a, 0)
    assert not ok
    assert any(c.type == ReservationConflict.NODE for c in conflicts)
