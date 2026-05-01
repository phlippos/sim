from collections import defaultdict
import os

from warehouse_msgs.msg import GridCell  # noqa: F401
from warehouse_msgs.msg import ReservationConflict


class ReservationTable:
    """
    Space-time reservation table backed by a ring buffer.

    Keys are (cell_x, cell_y, time_slot % ring_buffer_size) so that old
    entries are silently overwritten once the ring wraps.  The caller must
    ensure ring_buffer_size > horizon_k to avoid aliasing.
    """

    def __init__(self, horizon_k: int, ring_buffer_size: int = 256):
        self._horizon_k = horizon_k
        self._rbs = ring_buffer_size
        # (x, y, slot % rbs) -> agent_id
        self._slots: dict = {}
        # agent_id -> list[tuple key]  — for efficient release
        self._agent_keys: dict = defaultdict(list)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def can_reserve(self, agent_id: str, cells: list, t_start: int):
        """
        Check whether agent_id can reserve the given cell sequence.

        Returns (True, []) if clean, or (False, [ReservationConflict, ...]).
        Slots already owned by agent_id itself are not treated as conflicts.
        """
        conflicts = []
        for i, cell in enumerate(cells):
            slot = t_start + i

            if slot >= t_start + self._horizon_k:
                c = ReservationConflict()
                c.type = ReservationConflict.OUT_OF_HORIZON
                c.time_slot = slot
                c.cell = cell
                c.other_agent_id = ''
                conflicts.append(c)
                continue

            key = self._key(cell.x, cell.y, slot)
            owner = self._slots.get(key)

            # NODE conflict: another agent already occupies this cell-slot
            if owner is not None and owner != agent_id:
                c = ReservationConflict()
                c.type = ReservationConflict.NODE
                c.time_slot = slot
                c.cell = cell
                c.other_agent_id = owner
                conflicts.append(c)

            # EDGE conflict: head-on swap between time (slot-1) and slot
            # Agent moves cells[i-1] -> cells[i]; another agent moves
            # cells[i] -> cells[i-1] in the same interval.
            if i > 0:
                prev_cell = cells[i - 1]
                # Who is at cells[i] at slot-1?
                key_other_prev = self._key(cell.x, cell.y, slot - 1)
                # Who is at cells[i-1] at slot?
                key_other_curr = self._key(prev_cell.x, prev_cell.y, slot)
                other_prev = self._slots.get(key_other_prev)
                other_curr = self._slots.get(key_other_curr)
                if (other_prev is not None
                        and other_prev != agent_id
                        and other_prev == other_curr):
                    c = ReservationConflict()
                    c.type = ReservationConflict.EDGE
                    c.time_slot = slot
                    c.cell = cell
                    c.other_agent_id = other_prev
                    conflicts.append(c)

        return len(conflicts) == 0, conflicts

    def commit(self, agent_id: str, cells: list, t_start: int) -> bool:
        """Atomically reserve all cells for agent_id if can_reserve passes."""
        ok, _ = self.can_reserve(agent_id, cells, t_start)
        if not ok:
            return False

        # Release previous reservation for this agent before writing new one
        self._do_release(agent_id)

        new_keys = []
        for i, cell in enumerate(cells):
            slot = t_start + i
            key = self._key(cell.x, cell.y, slot)
            self._slots[key] = agent_id
            new_keys.append(key)

        self._agent_keys[agent_id] = new_keys

        if os.environ.get('RESERVATION_DEBUG') == '1':
            self._assert_invariants()

        return True

    def release(self, agent_id: str) -> bool:
        """Remove all reservations held by agent_id."""
        self._do_release(agent_id)
        return True

    def query(self, cell, time_slot: int):
        """Return owner agent_id for (cell, time_slot), or None."""
        key = self._key(cell.x, cell.y, time_slot)
        return self._slots.get(key)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _key(self, x: int, y: int, slot: int) -> tuple:
        return (x, y, slot % self._rbs)

    def _do_release(self, agent_id: str):
        for key in self._agent_keys.get(agent_id, []):
            if self._slots.get(key) == agent_id:
                del self._slots[key]
        self._agent_keys.pop(agent_id, None)

    def _assert_invariants(self):
        # Invariant 1: dict keys are unique by definition, so verify
        # via agent_keys that no two agents map to the same key.
        seen: dict = {}
        for agent, keys in self._agent_keys.items():
            for key in keys:
                if key in seen:
                    raise AssertionError(
                        f'Double booking at {key}: '
                        f'{seen[key]} and {agent}')
                seen[key] = agent

        # Invariant 2: No head-on swaps between adjacent time slots.
        for key, agent_a in list(self._slots.items()):
            x, y, slot_mod = key
            next_mod = (slot_mod + 1) % self._rbs
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                agent_b = self._slots.get((nx, ny, slot_mod))
                if agent_b is None or agent_b == agent_a:
                    continue
                # Swap: A moves to (nx,ny), B moves to (x,y) at next slot
                if (self._slots.get((nx, ny, next_mod)) == agent_a
                        and self._slots.get((x, y, next_mod)) == agent_b):
                    raise AssertionError(
                        f'Head-on swap: {agent_a}<->{agent_b} '
                        f'between ({x},{y}) and ({nx},{ny}) '
                        f'at slot_mod {slot_mod}->{next_mod}')

    # ------------------------------------------------------------------
    # Read-only accessors for InvariantChecker / tests
    # ------------------------------------------------------------------

    @property
    def slots(self) -> dict:
        return self._slots

    @property
    def agent_keys(self) -> dict:
        return dict(self._agent_keys)

    @property
    def rbs(self) -> int:
        return self._rbs
