#!/usr/bin/env python3
"""
generate_scenarios.py — Create all scenario configs for the experiment matrix.

Station placement rules:
  - Pickup:  shelf-adjacent cells, spread across map interior
  - Dropoff: shelf-adjacent cells, scattered everywhere (any shelf = dropoff point)
  - Charger: corner/edge cells, count scales with agent count (~1 per 3 agents)
  - Station count scales with map free area

Factor matrix:
    3 Maps × 3 Loads × 5 Policies × 5 Seeds = 225 runs

Usage:
    python3 generate_scenarios.py --output-dir scenarios/
"""

import os
import yaml
import argparse
from itertools import product


# ═══════════════════════════════════════════════════════
#  Maps
# ═══════════════════════════════════════════════════════

MAPS = {
    "A": {
        "file": "maps/map_A_narrow.yaml",
        "label": "narrow",
        # Pickup stations: deep in shelving aisles, shelf-adjacent
        "pickup": [
            {"id": 0,  "cx": 6,  "cy": 2,  "capacity": 2, "service_time": 2.0},
            {"id": 1,  "cx": 9,  "cy": 6,  "capacity": 2, "service_time": 2.0},
            {"id": 2,  "cx": 12, "cy": 9,  "capacity": 2, "service_time": 2.0},
            {"id": 3,  "cx": 6,  "cy": 14, "capacity": 2, "service_time": 2.0},
            {"id": 4,  "cx": 9,  "cy": 17, "capacity": 2, "service_time": 2.0},
        ],
        # Dropoff stations: next to shelves, scattered throughout
        "dropoff": [
            {"id": 10, "cx": 3,  "cy": 1,  "capacity": 2, "service_time": 1.0},
            {"id": 11, "cx": 15, "cy": 3,  "capacity": 2, "service_time": 1.0},
            {"id": 12, "cx": 6,  "cy": 7,  "capacity": 2, "service_time": 1.0},
            {"id": 13, "cx": 12, "cy": 5,  "capacity": 2, "service_time": 1.0},
            {"id": 14, "cx": 3,  "cy": 11, "capacity": 2, "service_time": 1.0},
            {"id": 15, "cx": 15, "cy": 13, "capacity": 2, "service_time": 1.0},
            {"id": 16, "cx": 9,  "cy": 14, "capacity": 2, "service_time": 1.0},
            {"id": 17, "cx": 3,  "cy": 18, "capacity": 2, "service_time": 1.0},
        ],
        # Charger positions: edges/corners, enough slots for all load levels
        "charger_positions": [
            (1, 1), (18, 1), (1, 18), (18, 18),
            (1, 8), (18, 8), (1, 12), (18, 12),
        ],
    },
    "B": {
        "file": "maps/map_B_mixed.yaml",
        "label": "mixed",
        "pickup": [
            {"id": 0,  "cx": 6,  "cy": 1,  "capacity": 3, "service_time": 2.0},
            {"id": 1,  "cx": 11, "cy": 7,  "capacity": 3, "service_time": 2.0},
            {"id": 2,  "cx": 6,  "cy": 12, "capacity": 3, "service_time": 2.0},
            {"id": 3,  "cx": 11, "cy": 16, "capacity": 3, "service_time": 2.0},
            {"id": 4,  "cx": 14, "cy": 3,  "capacity": 3, "service_time": 2.0},
            {"id": 5,  "cx": 7,  "cy": 8,  "capacity": 3, "service_time": 2.0},
        ],
        "dropoff": [
            {"id": 10, "cx": 3,  "cy": 2,  "capacity": 3, "service_time": 1.0},
            {"id": 11, "cx": 7,  "cy": 1,  "capacity": 3, "service_time": 1.0},
            {"id": 12, "cx": 14, "cy": 6,  "capacity": 3, "service_time": 1.0},
            {"id": 13, "cx": 3,  "cy": 8,  "capacity": 3, "service_time": 1.0},
            {"id": 14, "cx": 11, "cy": 11, "capacity": 3, "service_time": 1.0},
            {"id": 15, "cx": 6,  "cy": 15, "capacity": 3, "service_time": 1.0},
            {"id": 16, "cx": 14, "cy": 17, "capacity": 3, "service_time": 1.0},
            {"id": 17, "cx": 3,  "cy": 17, "capacity": 3, "service_time": 1.0},
            {"id": 18, "cx": 18, "cy": 9,  "capacity": 3, "service_time": 1.0},
            {"id": 19, "cx": 8,  "cy": 4,  "capacity": 3, "service_time": 1.0},
        ],
        "charger_positions": [
            (1, 1), (18, 1), (1, 18), (18, 18),
            (1, 9), (18, 9), (10, 4), (10, 14),
        ],
    },
    "C": {
        "file": "maps/map_C_wide.yaml",
        "label": "wide",
        "pickup": [
            {"id": 0,  "cx": 3,  "cy": 2,  "capacity": 3, "service_time": 2.0},
            {"id": 1,  "cx": 8,  "cy": 6,  "capacity": 3, "service_time": 2.0},
            {"id": 2,  "cx": 15, "cy": 3,  "capacity": 3, "service_time": 2.0},
            {"id": 3,  "cx": 3,  "cy": 11, "capacity": 3, "service_time": 2.0},
            {"id": 4,  "cx": 8,  "cy": 14, "capacity": 3, "service_time": 2.0},
            {"id": 5,  "cx": 15, "cy": 10, "capacity": 3, "service_time": 2.0},
            {"id": 6,  "cx": 3,  "cy": 15, "capacity": 3, "service_time": 2.0},
        ],
        "dropoff": [
            {"id": 10, "cx": 6,  "cy": 2,  "capacity": 3, "service_time": 1.0},
            {"id": 11, "cx": 13, "cy": 3,  "capacity": 3, "service_time": 1.0},
            {"id": 12, "cx": 3,  "cy": 7,  "capacity": 3, "service_time": 1.0},
            {"id": 13, "cx": 8,  "cy": 7,  "capacity": 3, "service_time": 1.0},
            {"id": 14, "cx": 15, "cy": 7,  "capacity": 3, "service_time": 1.0},
            {"id": 15, "cx": 6,  "cy": 11, "capacity": 3, "service_time": 1.0},
            {"id": 16, "cx": 13, "cy": 11, "capacity": 3, "service_time": 1.0},
            {"id": 17, "cx": 3,  "cy": 14, "capacity": 3, "service_time": 1.0},
            {"id": 18, "cx": 15, "cy": 15, "capacity": 3, "service_time": 1.0},
            {"id": 19, "cx": 17, "cy": 1,  "capacity": 3, "service_time": 1.0},
            {"id": 20, "cx": 18, "cy": 17, "capacity": 3, "service_time": 1.0},
            {"id": 21, "cx": 6,  "cy": 15, "capacity": 3, "service_time": 1.0},
        ],
        "charger_positions": [
            (1, 1), (18, 1), (1, 18), (18, 18),
            (1, 9), (18, 9), (9, 1), (9, 18),
        ],
    },
}


# ═══════════════════════════════════════════════════════
#  Loads — charger count scales with agent count
# ═══════════════════════════════════════════════════════

LOADS = {
    "low":  {"rate_per_hour": 10, "agent_count": 5,  "charger_count": 2},
    "mid":  {"rate_per_hour": 30, "agent_count": 10, "charger_count": 4},
    "high": {"rate_per_hour": 60, "agent_count": 20, "charger_count": 8},
}

POLICIES = {
    "S0":        {"avoidance": "none", "reservation": False, "assignment": "fifo"},
    "S1_VO":     {"avoidance": "VO",   "reservation": False, "assignment": "fifo"},
    "S1_RVO":    {"avoidance": "RVO",  "reservation": False, "assignment": "fifo"},
    "S1_ORCA":   {"avoidance": "ORCA", "reservation": False, "assignment": "fifo"},
    "S2":        {"avoidance": "ORCA", "reservation": True,  "assignment": "hungarian"},
    # FIX-04 ablation policies: isolate Hungarian vs Reservation contributions
    "S2_NO_RES": {"avoidance": "ORCA", "reservation": False, "assignment": "hungarian"},
    "S2_NO_HUN": {"avoidance": "ORCA", "reservation": True,  "assignment": "fifo"},
}

# Subset used for the FIX-04 ablation matrix (3 maps × 3 loads × 5 seeds × 2 policies = 90 runs)
ABLATION_POLICIES = ["S2_NO_RES", "S2_NO_HUN"]

SEEDS = [42, 123, 456, 789, 1024]


# ═══════════════════════════════════════════════════════
#  Build one scenario
# ═══════════════════════════════════════════════════════

def build_scenario(map_id, load_id, policy_id, seed):
    m = MAPS[map_id]
    l = LOADS[load_id]
    p = POLICIES[policy_id]

    name = f"{map_id}_{load_id}_{policy_id}_seed{seed}"

    # Chargers: take first N from the map's charger positions
    charger_count = l["charger_count"]
    charger_positions = m["charger_positions"][:charger_count]
    chargers = [
        {"id": 100 + i, "cx": pos[0], "cy": pos[1], "capacity": 2}
        for i, pos in enumerate(charger_positions)
    ]

    # Pickup / dropoff IDs for order generation
    pickup_ids = [s["id"] for s in m["pickup"]]
    dropoff_ids = [s["id"] for s in m["dropoff"]]

    return {
        "scenario": {
            "name":         name,
            "map_id":       map_id,
            "load_id":      load_id,
            "policy_id":    policy_id,
            "seed":         seed,
            "duration":     180,
            "dt":           0.1,
        },

        "map": {"file": m["file"]},

	"stations": (
	    [dict(s, type="pickup")  for s in m["pickup"]] +
	    [dict(s, type="dropoff") for s in m["dropoff"]] +
	    [dict(s, type="charger") for s in chargers]
	),

        "agents": {
            "count":             l["agent_count"],
            "spawn_mode": "at_chargers",
            "spawn_position": [],
            "max_speed":         1.5,
            "max_accel":         2.0,
            "max_turn":          3.14,
            "alpha_max":         6.28,
            "radius":            0.15,
        },

        "orders": {
            "rate":    l["rate_per_hour"],
            "mode":             "poisson",
            "pickup_stations":  pickup_ids,
            "dropoff_stations": dropoff_ids,
        },

        "policy": {
            "avoidance":         p["avoidance"],
            "reservation":       p["reservation"],
            "assignment":        p["assignment"],
            "congestion_weight": 0.0,
        },

        "avoidance_config": {
            "tau":             0.8,
            "neighbor_dist":   3.0,
            "max_neighbors":   10,
            "safety_buffer":   0.05,
            "min_speed":       0.15,
            "stall_threshold": 1.0,
            "stall_perturb":   0.05,
        },

        "flowfield":  {"dt_plan": 0.2, "goal_reach_dist": 0.3},
        "mission":    {"loading_time": 2.0, "unloading_time": 1.0},

        "metrics": {
            "output_dir":                  f"results/{name}/",
            "collision_radius_multiplier": 2.0,
            "gridlock_threshold_sec":      10.0,
        },
    }


# ═══════════════════════════════════════════════════════
#  Generate all + manifest
# ═══════════════════════════════════════════════════════

def generate_all(output_dir, policies=None, seeds=None, maps=None, loads=None):
    os.makedirs(output_dir, exist_ok=True)

    use_maps     = maps     or list(MAPS.keys())
    use_loads    = loads    or list(LOADS.keys())
    use_policies = policies or list(POLICIES.keys())
    use_seeds    = seeds    or SEEDS

    count = 0
    summary = []

    for map_id, load_id, policy_id, seed in product(
        use_maps, use_loads, use_policies, use_seeds
    ):
        sc = build_scenario(map_id, load_id, policy_id, seed)
        name = sc["scenario"]["name"]
        filepath = os.path.join(output_dir, f"{name}.yaml")
        with open(filepath, "w") as f:
            yaml.dump(sc, f, default_flow_style=False, sort_keys=False)
        summary.append({"name": name, "map": map_id, "load": load_id,
                         "policy": policy_id, "seed": seed, "file": filepath})
        count += 1

    # Manifest
    manifest = {
        "total_runs": count,
        "maps": use_maps, "loads": use_loads,
        "policies": use_policies, "seeds": use_seeds,
        "station_summary": {},
        "runs": summary,
    }
    for mid in use_maps:
        m = MAPS[mid]
        manifest["station_summary"][mid] = {
            "pickup_count": len(m["pickup"]),
            "dropoff_count": len(m["dropoff"]),
            "charger_slots": len(m["charger_positions"]),
        }

    with open(os.path.join(output_dir, "manifest.yaml"), "w") as f:
        yaml.dump(manifest, f, default_flow_style=False, sort_keys=False)

    print(f"\nGenerated {count} scenarios in {output_dir}/")
    print(f"  Maps:     {use_maps}")
    print(f"  Loads:    {use_loads}")
    print(f"  Policies: {use_policies}")
    print(f"  Seeds:    {use_seeds}")
    print(f"  Total:    {count}")
    print(f"\nStation counts per map:")
    for mid in use_maps:
        m = MAPS[mid]
        print(f"  {mid} ({m['label']}): "
              f"{len(m['pickup'])} pickup, "
              f"{len(m['dropoff'])} dropoff, "
              f"{len(m['charger_positions'])} charger slots")
    print(f"\nChargers per load level:")
    for lid, lcfg in LOADS.items():
        print(f"  {lid}: {lcfg['charger_count']} chargers for {lcfg['agent_count']} agents "
              f"(ratio 1:{lcfg['agent_count']//lcfg['charger_count']:.0f})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="scenarios/")
    parser.add_argument("--policies", nargs="+", default=None)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--maps", nargs="+", default=None)
    parser.add_argument("--loads", nargs="+", default=None)
    args = parser.parse_args()
    generate_all(args.output_dir,
                 policies=args.policies,
                 seeds=SEEDS[:args.seeds],
                 maps=args.maps,
                 loads=args.loads)


if __name__ == "__main__":
    main()
