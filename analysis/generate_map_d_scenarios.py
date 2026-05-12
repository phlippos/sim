#!/usr/bin/env python3
"""generate_map_d_scenarios.py — FIX-11: create 25 scenarios for map_D_bottleneck.

5 policies × 5 seeds, high load only (bottleneck stress test).
Pickups in left zone (cols 1-8), dropoffs in right zone (cols 10-17).
Chargers at margin corners.
"""
from __future__ import annotations
from pathlib import Path

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "scenarios"
SEEDS    = [42, 123, 456, 789, 1024]
POLICIES = [
    ("S0",        "NONE",  False, "fifo",     1.0),
    ("S1_VO",     "VO",    False, "fifo",     1.0),
    ("S1_RVO",    "RVO",   False, "fifo",     1.0),
    ("S1_ORCA",   "ORCA",  False, "fifo",     1.0),
    ("S2",        "ORCA",  True,  "hungarian", 0.0),
]

# Stations: pickups in left zone aisle intersections, dropoffs in right zone
STATIONS = """stations:
- id: 0
  cx: 2
  cy: 3
  capacity: 2
  service_time: 2.0
  type: pickup
- id: 1
  cx: 5
  cy: 6
  capacity: 2
  service_time: 2.0
  type: pickup
- id: 2
  cx: 2
  cy: 9
  capacity: 2
  service_time: 2.0
  type: pickup
- id: 3
  cx: 5
  cy: 12
  capacity: 2
  service_time: 2.0
  type: pickup
- id: 4
  cx: 2
  cy: 15
  capacity: 2
  service_time: 2.0
  type: pickup
- id: 10
  cx: 11
  cy: 3
  capacity: 2
  service_time: 1.0
  type: dropoff
- id: 11
  cx: 14
  cy: 6
  capacity: 2
  service_time: 1.0
  type: dropoff
- id: 12
  cx: 11
  cy: 9
  capacity: 2
  service_time: 1.0
  type: dropoff
- id: 13
  cx: 14
  cy: 12
  capacity: 2
  service_time: 1.0
  type: dropoff
- id: 14
  cx: 11
  cy: 15
  capacity: 2
  service_time: 1.0
  type: dropoff
- id: 100
  cx: 1
  cy: 1
  capacity: 3
  type: charger
- id: 101
  cx: 8
  cy: 1
  capacity: 3
  type: charger
- id: 102
  cx: 1
  cy: 18
  capacity: 3
  type: charger
- id: 103
  cx: 8
  cy: 18
  capacity: 3
  type: charger
- id: 104
  cx: 10
  cy: 1
  capacity: 3
  type: charger
- id: 105
  cx: 17
  cy: 1
  capacity: 3
  type: charger
- id: 106
  cx: 10
  cy: 18
  capacity: 3
  type: charger
- id: 107
  cx: 17
  cy: 18
  capacity: 3
  type: charger"""

ORDERS = """orders:
  rate: 60
  mode: poisson
  pickup_stations:
  - 0
  - 1
  - 2
  - 3
  - 4
  dropoff_stations:
  - 10
  - 11
  - 12
  - 13
  - 14"""

AGENTS = """agents:
  count: 20
  spawn_mode: at_chargers
  spawn_position: []
  max_speed: 1.5
  max_accel: 2.0
  max_turn: 3.14
  alpha_max: 6.28
  radius: 0.15"""

AVOIDANCE_CFG = """avoidance_config:
  tau: 0.8
  neighbor_dist: 3.0
  max_neighbors: 10
  safety_buffer: 0.05
  min_speed: 0.15
  stall_threshold: 1.0
  stall_perturb: 0.05"""

FLOWFIELD_S2 = """flowfield:
  dt_plan: 0.2
  goal_reach_dist: 0.3"""

FLOWFIELD_S1 = """flowfield:
  dt_plan: 0.2
  goal_reach_dist: 0.3
  congestion_weight: 1.0
  congestion_decay: 0.90
  congestion_incr: 0.20
  stationary_threshold: 45
  corridor_arbitration: true
  field_recompute_interval: 20
  replan_cooldown_frames: 20"""

MISSION = """mission:
  loading_time: 2.0
  unloading_time: 1.0"""

created = 0
for pol_id, avoidance, reservation, assignment, cong_w in POLICIES:
    for seed in SEEDS:
        name = f"D_high_{pol_id}_seed{seed}"
        path = SCENARIOS_DIR / f"{name}.yaml"
        if path.exists():
            print(f"  EXISTS: {path.name}")
            continue

        res_str = "true" if reservation else "false"
        flowfield = FLOWFIELD_S2 if pol_id == "S2" else FLOWFIELD_S1

        text = f"""scenario:
  name: {name}
  map_id: D
  load_id: high
  policy_id: {pol_id}
  seed: {seed}
  duration: 180
  dt: 0.1
map:
  file: maps/map_D_bottleneck.yaml
{STATIONS}
{AGENTS}
{ORDERS}
policy:
  avoidance: {avoidance}
  reservation: {res_str}
  assignment: {assignment}
  congestion_weight: {cong_w}
{AVOIDANCE_CFG}
{flowfield}
{MISSION}
metrics:
  output_dir: results/{name}/
  collision_radius_multiplier: 2.0
  gridlock_threshold_sec: 10.0
"""
        path.write_text(text)
        created += 1
        print(f"  created: {path.name}")

print(f"\nDone — {created} new scenarios.")
