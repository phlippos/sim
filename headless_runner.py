#!/usr/bin/env python3
"""
Headless fast scenario runner.

Each scenario is executed in a child process so that rclpy can be
initialised fresh.  The child cancels the ROS2 wall-clock timer and
drives ticks in a tight Python loop, so a 180 s scenario finishes in
a few seconds instead of 3 minutes.

Usage (from ros2_ws/ after:  source install/setup.bash):
    python3 headless_runner.py                     # four representative runs
    python3 headless_runner.py scenarios/X.yaml    # explicit list
    python3 headless_runner.py --filter S1_ORCA    # glob filter
"""

import argparse
import glob
import json
import os
import subprocess
import sys
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCENARIOS_DIR = os.path.join(HERE, "scenarios")
RESULTS_DIR   = os.path.join(HERE, "results")

DEFAULT_SCENARIOS = [
    "A_mid_S0_seed42.yaml",
    "A_mid_S1_VO_seed42.yaml",
    "A_mid_S1_RVO_seed42.yaml",
    "A_mid_S1_ORCA_seed42.yaml",
]

# ─────────────────────────────────────────────────────────────────────────────
#  Child-process entry point
#  Invoked as:  python3 headless_runner.py --child <scenario_path>
# ─────────────────────────────────────────────────────────────────────────────

CHILD_SCRIPT = textwrap.dedent("""
import os, sys, time

# ROS2 + workspace Python paths.
# WorldServer uses flat imports (bringup.py does sys.path.append(__file__))
# so the inner build/WorldServer/WorldServer directory must be on the path.
for p in (
    "/opt/ros/humble/lib/python3.10/site-packages",
    "{ws}/build/WorldServer/WorldServer",
    "{ws}/build/WarehouseTools",
    "{ws}/install/warehouse_msgs/local/lib/python3.10/dist-packages",
):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("AMENT_PREFIX_PATH",
    "/opt/ros/humble"
    ":{ws}/install/WorldServer"
    ":{ws}/install/WarehouseTools"
    ":{ws}/install/warehouse_msgs")
os.environ.setdefault("RMW_IMPLEMENTATION", "rmw_fastrtps_cpp")

import rclpy
rclpy.init(args=["--ros-args", "-p", "scenario_file:={scenario}"])

from WorldNode import WorldNode

world = WorldNode()
world._timer.cancel()   # no wall-clock pacing

wall_start = time.perf_counter()
tick_count = 0

while not world._finished:
    try:
        world._onTick()
    except SystemExit:
        break
    tick_count += 1

wall_elapsed = time.perf_counter() - wall_start
sim_time = world._clockPublisher.getCurrentT()
print(f"[DONE] ticks={{tick_count}} sim={{sim_time:.1f}}s wall={{wall_elapsed:.2f}}s "
      f"speed={{sim_time/max(wall_elapsed,1e-9):.0f}}x", flush=True)
try:
    rclpy.shutdown()
except Exception:
    pass
""")


def run_one(scenario_path: str) -> dict:
    """Run a single scenario in a child process; return parsed summary dict."""
    name = os.path.splitext(os.path.basename(scenario_path))[0]
    script = CHILD_SCRIPT.format(ws=HERE, scenario=scenario_path)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    print(f"\n{'═'*62}")
    print(f"  ▶  {name}")
    print(f"{'═'*62}", flush=True)

    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=False,   # let stdout/stderr stream live to terminal
        timeout=600,
    )
    elapsed = time.perf_counter() - t0

    if proc.returncode not in (0, None):
        print(f"  ✗  exit {proc.returncode}", flush=True)

    # Read summary written by KPI
    summary_path = os.path.join(RESULTS_DIR, name, "summary.json")
    if os.path.exists(summary_path):
        with open(summary_path) as f:
            return json.load(f)
    return {}


# ─────────────────────────────────────────────────────────────────────────────
#  Results table
# ─────────────────────────────────────────────────────────────────────────────

def _fmt(v, fmt=".1f"):
    if isinstance(v, float):
        return format(v, fmt)
    return str(v) if v is not None else "?"


def print_table(rows: list) -> None:
    W = 40
    print(f"\n{'═'*84}")
    print(f"  {'RESULTS SUMMARY':^80}")
    print(f"{'═'*84}")
    print(f"  {'Scenario':<{W}} {'Created':>8} {'Done':>6} "
          f"{'Thru/hr':>8} {'CycP50':>7} {'CycP95':>7} {'Collisions':>11}")
    print(f"  {'─'*82}")

    for name, s in rows:
        op = s.get("operations", {})
        sa = s.get("safety", {})
        print(f"  {name:<{W}}"
              f" {_fmt(op.get('orders_created')):>8}"
              f" {_fmt(op.get('orders_completed')):>6}"
              f" {_fmt(op.get('throughput_per_hour')):>8}"
              f" {_fmt(op.get('cycle_time_p50')):>7}"
              f" {_fmt(op.get('cycle_time_p95')):>7}"
              f" {_fmt(sa.get('collision_count')):>11}")

    print(f"{'═'*84}\n")


# ─────────────────────────────────────────────────────────────────────────────
#  CLI
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Headless warehouse sim runner")
    parser.add_argument("scenarios", nargs="*",
                        help="Scenario YAML files (default: 4 representative runs)")
    parser.add_argument("--filter", default="",
                        help="Glob substring to filter scenarios/ directory")
    args = parser.parse_args()

    if args.scenarios:
        paths = [os.path.abspath(p) for p in args.scenarios]
    elif args.filter:
        matched = sorted(glob.glob(os.path.join(SCENARIOS_DIR, f"*{args.filter}*.yaml")))
        if not matched:
            print(f"No scenarios matching '*{args.filter}*' in {SCENARIOS_DIR}/")
            sys.exit(1)
        paths = matched
    else:
        paths = [os.path.join(SCENARIOS_DIR, f) for f in DEFAULT_SCENARIOS]

    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        print("ERROR — files not found:")
        for m in missing:
            print(f"  {m}")
        sys.exit(1)

    os.makedirs(RESULTS_DIR, exist_ok=True)

    results = []
    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        summary = run_one(path)
        results.append((name, summary))

    print_table(results)


if __name__ == "__main__":
    main()
