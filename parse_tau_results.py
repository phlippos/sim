#!/usr/bin/env python3
"""Parse tau-sweep results and print a comparison table."""

import json
import os
import glob

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")

RUNS = [
    ("T1", 2.0, ["tau_T1_A_high_S1_ORCA_seed42",
                  "tau_T1_A_high_S1_RVO_seed42",
                  "tau_T1_A_high_S1_VO_seed42"]),
    ("T2", 1.2, ["tau_T2_A_high_S1_ORCA_seed42",
                  "tau_T2_A_high_S1_RVO_seed42",
                  "tau_T2_A_high_S1_VO_seed42"]),
    ("T3", 0.8, ["tau_T3_A_high_S1_ORCA_seed42",
                  "tau_T3_A_high_S1_RVO_seed42",
                  "tau_T3_A_high_S1_VO_seed42"]),
    ("T4", 0.5, ["tau_T4_A_high_S1_ORCA_seed42",
                  "tau_T4_A_high_S1_RVO_seed42",
                  "tau_T4_A_high_S1_VO_seed42"]),
]


def load(name):
    path = os.path.join(RESULTS_DIR, name, "summary.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def fmt(v, decimals=1):
    if v is None or v == "?":
        return "—"
    try:
        return f"{float(v):.{decimals}f}"
    except Exception:
        return str(v)


print()
print(f"{'Run':<4} {'tau':>5}  {'Policy':<6}  {'Coll':>6} {'Grid':>6} {'Thru/h':>8} {'Cyc95':>7} {'TTC5':>7}")
print("─" * 60)

for tag, tau, names in RUNS:
    for name in names:
        policy = name.split("_S1_")[1].split("_seed")[0]
        data = load(name)
        if data is None:
            print(f"{tag:<4} {tau:>5}  {policy:<6}  {'(not done)':>6}")
            continue
        sa = data.get("safety", {})
        op = data.get("operations", {})
        print(
            f"{tag:<4} {tau:>5}  {policy:<6}  "
            f"{fmt(sa.get('collision_count'),0):>6} "
            f"{fmt(sa.get('gridlock_count'),0):>6} "
            f"{fmt(op.get('throughput_per_hour')):>8} "
            f"{fmt(op.get('cycle_time_p95')):>7} "
            f"{fmt(sa.get('ttc_p5')):>7}"
        )
    print()
