#!/usr/bin/env python3
"""
test_corridor_junction.py — FIX-05 acceptance test.

Verifies that FlowFieldPlanner correctly detects junction cells (free
non-corridor cells adjacent to 2+ distinct corridor segments) and, when an
agent occupies such a cell, marks all connected segments as occupied.

The test uses pure-Python mock objects — no ROS2 or C++ needed.
"""

import sys
import types
import unittest
from types import SimpleNamespace
from collections import deque


# ─────────────────────────────────────────────────────────────────────────────
#  Stub out ROS2 / C++ imports so FlowFieldPlanner can be imported standalone
# ─────────────────────────────────────────────────────────────────────────────

def _make_stub(name):
    m = types.ModuleType(name)
    m.TimedPath   = object
    m.PoseStamped = object
    sys.modules[name] = m
    return m

_make_stub("TimedPath")

# Patch the import so 'from TimedPath import ...' succeeds
sys.modules["TimedPath"].TimedPath   = type("TimedPath",   (), {})
sys.modules["TimedPath"].PoseStamped = type("PoseStamped", (), {})

import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__),
                                "../src/WorldServer/WorldServer"))
from FlowFieldPlanner import FlowFieldPlanner


# ─────────────────────────────────────────────────────────────────────────────
#  Minimal grid builder
# ─────────────────────────────────────────────────────────────────────────────

class _MockCell:
    """Hashable cell object matching the GridMap.Cell interface."""
    __slots__ = ("cx", "cy")

    def __init__(self, cx, cy):
        self.cx = cx
        self.cy = cy

    def __hash__(self):
        return hash((self.cx, self.cy))

    def __eq__(self, other):
        return isinstance(other, _MockCell) and self.cx == other.cx and self.cy == other.cy

    def __repr__(self):
        return f"Cell({self.cx},{self.cy})"


def _cell(cx, cy):
    return _MockCell(cx, cy)


def build_grid(isCorridor_mask, free_mask=None):
    """Return a mock GridMap from boolean masks (list[list[bool]]).

    isCorridor_mask[cy][cx] = True  → corridor cell
    free_mask[cy][cx]       = True  → free (non-wall) cell (defaults to True everywhere)
    """
    h = len(isCorridor_mask)
    w = len(isCorridor_mask[0])

    if free_mask is None:
        free_mask = [[True] * w for _ in range(h)]

    data = [[_cell(cx, cy) for cx in range(w)] for cy in range(h)]
    isCorridor = [[isCorridor_mask[cy][cx] for cx in range(w)] for cy in range(h)]
    isDoor     = [[False] * w for _ in range(h)]

    # Build freeNeighbors: for each free cell, list its free (cardinal) neighbors
    freeNeighbors = {}
    for cy in range(h):
        for cx in range(w):
            if not free_mask[cy][cx]:
                continue
            nbrs = []
            for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]:
                nx, ny = cx+dx, cy+dy
                if 0 <= nx < w and 0 <= ny < h and free_mask[ny][nx]:
                    nbrs.append(data[ny][nx])
            if nbrs:
                freeNeighbors[data[cy][cx]] = {"neighbors": nbrs, "orientations": []}

    grid = SimpleNamespace(
        width=w, height=h,
        isCorridor=isCorridor,
        isDoor=isDoor,
        data=data,
        freeNeighbors=freeNeighbors,
    )

    def worldToCell(x, y):
        cx, cy = int(x), int(y)
        if 0 <= cx < w and 0 <= cy < h:
            return data[cy][cx]
        return None

    def inBounds(cx, cy):
        return 0 <= cx < w and 0 <= cy < h

    grid.worldToCell = worldToCell
    grid.inBounds    = inBounds
    return grid


# ─────────────────────────────────────────────────────────────────────────────
#  Mock world / agent helpers
# ─────────────────────────────────────────────────────────────────────────────

def make_agent(aid, cx, cy):
    pose = SimpleNamespace(x=float(cx), y=float(cy))
    return SimpleNamespace(
        getAgentId=lambda: aid,
        getPose=lambda: pose,
    )


def make_world(agents):
    def forEachAgent(fn):
        for a in agents:
            fn(a)
    return SimpleNamespace(forEachAgent=forEachAgent)


# ─────────────────────────────────────────────────────────────────────────────
#  L-junction layout
# ─────────────────────────────────────────────────────────────────────────────
#
#  Grid (7 wide × 7 tall), row 0 at top, # = wall, C = corridor, J = junction
#
#   col:  0  1  2  3  4  5  6
#    r0:  #  #  #  #  #  #  #
#    r1:  #  C  J  #  #  #  #
#    r2:  #  C  J  #  #  #  #
#    r3:  #  C  J  C  C  C  #   ← horizontal arm (row 3, cols 2-5)
#    r4:  #  #  #  #  #  #  #
#    r5:  #  #  #  #  #  #  #
#    r6:  #  #  #  #  #  #  #
#
#  Vertical segment:   (cx=1, cy=1), (cx=1, cy=2), (cx=1, cy=3)  → seg 0
#  Horizontal segment: (cx=3, cy=3), (cx=4, cy=3), (cx=5, cy=3)  → seg 1
#  Junction cell:      (cx=2, cy=3) — adjacent to both segments
#  Also:               (cx=2, cy=1), (cx=2, cy=2) are junction cells for the vertical arm
#
#  For simplicity, we use a minimal 5×5 layout:
#
#   col:  0  1  2  3  4
#    r0:  #  #  #  #  #
#    r1:  #  C  J  #  #
#    r2:  #  C  J  C  #
#    r3:  #  #  #  #  #
#    r4:  #  #  #  #  #
#
#  Vert segment:  (1,1),(1,2)  → seg A
#  Horiz segment: (3,2)        → seg B   (single-cell for simplicity)
#  Junction cells: (2,1),(2,2) — both border vert; (2,2) also borders horiz
#  → (2,2) is adjacent to both seg A and seg B

H5, W5 = 5, 5

def _l_junction_grid():
    # isCorridor mask (H=5, W=5)
    ic = [[False]*W5 for _ in range(H5)]
    ic[1][1] = True   # vert arm top
    ic[2][1] = True   # vert arm bottom (connects to junction row)
    ic[2][3] = True   # horiz arm

    # free_mask: all True except corners/walls we want blocked
    # We only need the cells participating in the junction to be free.
    free = [[False]*W5 for _ in range(H5)]
    free[1][1] = True   # vert corridor
    free[2][1] = True   # vert corridor
    free[1][2] = True   # junction (adjacent to vert top)
    free[2][2] = True   # junction (adjacent to both vert bottom and horiz)
    free[2][3] = True   # horiz corridor

    return build_grid(ic, free)


# ─────────────────────────────────────────────────────────────────────────────
#  Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestJunctionDetection(unittest.TestCase):

    def setUp(self):
        self.grid = _l_junction_grid()
        self.fp   = FlowFieldPlanner(self.grid, {"corridor_arbitration": False,
                                                  "reservation": False})

    def test_two_segments_created(self):
        """Vertical and horizontal arms must be two distinct segments."""
        self.assertEqual(self.fp._num_corridor_segments, 2,
                         "Expected 2 corridor segments (vert + horiz)")

    def test_junction_cell_detected(self):
        """Cell (2,2) must be in _junction_to_segs: it touches both segments."""
        jts = self.fp._junction_to_segs
        self.assertIn((2, 2), jts,
                      "Cell (2,2) must be identified as a junction")
        self.assertEqual(len(jts[(2, 2)]), 2,
                         "Junction (2,2) must reference exactly 2 segments")

    def test_junction_occupies_all_adjacent_segments(self):
        """An agent in junction cell (2,2) must appear in both segments' occupants."""
        agent = make_agent(aid=0, cx=2, cy=2)
        world = make_world([agent])
        self.fp._scanCorridorOccupancy(world)

        occupied = [sid for sid, occ in self.fp._segment_occupants.items()
                    if 0 in occ]
        self.assertEqual(len(occupied), 2,
                         "Agent in junction must occupy both adjacent segments; "
                         f"got occupancy in segments: {occupied}")

    def test_corridor_agent_occupies_one_segment(self):
        """An agent inside a regular corridor cell occupies exactly one segment."""
        agent = make_agent(aid=1, cx=1, cy=1)  # inside the vert segment
        world = make_world([agent])
        self.fp._scanCorridorOccupancy(world)

        occupied = [sid for sid, occ in self.fp._segment_occupants.items()
                    if 1 in occ]
        self.assertEqual(len(occupied), 1,
                         "Agent in regular corridor must occupy exactly 1 segment")

    def test_no_junction_false_positives(self):
        """A cell adjacent to only one segment is NOT a junction."""
        jts = self.fp._junction_to_segs
        # (1,2) in our grid is adjacent to vert corridor on its right...
        # actually (2,1) is only adjacent to vert segment (1,1)
        # Check it's not in jts with 2+ segs
        if (2, 1) in jts:
            self.assertEqual(len(jts[(2, 1)]), 1,
                             "Cell (2,1) is only adjacent to vert segment; "
                             "must not be a multi-seg junction")


class TestJunctionBlockingIntegration(unittest.TestCase):
    """Test that junction occupancy propagates through the gating pass."""

    def setUp(self):
        self.grid = _l_junction_grid()
        self.fp   = FlowFieldPlanner(self.grid, {"corridor_arbitration": True,
                                                  "reservation": False})

    def test_segments_blocked_when_junction_occupied(self):
        """After scan: both segments show the junction agent as an occupant."""
        agent_in_junc = make_agent(aid=99, cx=2, cy=2)
        world = make_world([agent_in_junc])
        self.fp._scanCorridorOccupancy(world)

        # Both segments must report occupants
        for sid in range(self.fp._num_corridor_segments):
            self.assertIn(99, self.fp._segment_occupants[sid],
                          f"Segment {sid} should be blocked by agent in junction")


if __name__ == "__main__":
    unittest.main()
