#!/usr/bin/env bash
# run_scenario.sh — run one warehouse simulation scenario and print results.
#
# Usage:
#   ./run_scenario.sh                                      # default scenario
#   ./run_scenario.sh scenarios/A_high_S1_ORCA_seed42.yaml
#   ./run_scenario.sh scenarios/A_mid_S0_seed123.yaml --rviz

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Parse args ───────────────────────────────────────────────────────────────
SCENARIO_ARG=""
USE_RVIZ="false"

for arg in "$@"; do
    case "$arg" in
        --rviz) USE_RVIZ="true" ;;
        *)      SCENARIO_ARG="$arg" ;;
    esac
done

if [[ -n "$SCENARIO_ARG" ]]; then
    # Resolve to absolute path
    SCENARIO_FILE="$(realpath "$SCENARIO_ARG")"
    if [[ ! -f "$SCENARIO_FILE" ]]; then
        echo "ERROR: scenario file not found: $SCENARIO_FILE" >&2
        exit 1
    fi
else
    SCENARIO_FILE="${SCRIPT_DIR}/scenarios/A_high_S1_ORCA_seed1024.yaml"
fi

SCENARIO_NAME="$(basename "$SCENARIO_FILE" .yaml)"
RESULTS_DIR="${SCRIPT_DIR}/results/${SCENARIO_NAME}"

# ── Source ROS 2 + workspace ─────────────────────────────────────────────────
source /opt/ros/humble/setup.bash
source "${SCRIPT_DIR}/install/setup.bash"

echo "============================================================"
echo "  Scenario : ${SCENARIO_NAME}"
echo "  File     : ${SCENARIO_FILE}"
echo "  Results  : ${RESULTS_DIR}"
echo "  RViz     : ${USE_RVIZ}"
echo "============================================================"
echo ""

# ── Run simulation ───────────────────────────────────────────────────────────
# ros2 launch blocks until WorldNode calls sys.exit() at end of scenario duration.
ros2 launch warehouse_bringup bringup.launch.py \
    scenario_file:="$SCENARIO_FILE" \
    use_rviz:="$USE_RVIZ" \
    || true   # WorldNode exits via sys.exit(0) which launch treats as non-zero

# ── Print results ────────────────────────────────────────────────────────────
SUMMARY="${RESULTS_DIR}/summary.json"

if [[ ! -f "$SUMMARY" ]]; then
    echo ""
    echo "WARNING: summary.json not found at ${SUMMARY}"
    echo "The simulation may not have completed its full duration."
    exit 1
fi

echo ""
echo "============================================================"
echo "  RESULTS: ${SCENARIO_NAME}"
echo "============================================================"

python3 - "$SUMMARY" <<'EOF'
import json, sys

with open(sys.argv[1]) as f:
    s = json.load(f)

ri = s["run_info"]
sy = s["system"]
sa = s["safety"]
op = s["operations"]
ut = s["utilization"]
qu = s["quality"]

print(f"\n  Run")
print(f"    Ticks       : {ri['tick_count']}")
print(f"    Duration    : {ri['sim_duration_s']:.1f} s")

print(f"\n  System performance")
print(f"    Frame time  : p50={sy['frame_time_p50_ms']:.1f} ms  p95={sy['frame_time_p95_ms']:.1f} ms")

print(f"\n  Safety")
print(f"    TTC         : p5={sa['ttc_p5']:.2f} s  p50={sa['ttc_p50']:.2f} s")
print(f"    Min dist    : p5={sa['min_distance_p5']:.3f} m")
print(f"    Collisions  : {sa['collision_count']}"
      + (" (collision-free)" if sa['collision_free'] else " ⚠"))
print(f"    Gridlocks   : {sa['gridlock_count']}")

print(f"\n  Operations")
print(f"    Throughput  : {op['throughput_per_hour']:.1f} orders/hour")
print(f"    Completed   : {op['orders_completed']} / {op['orders_created']} created")
print(f"    Cycle time  : p50={op['cycle_time_p50']:.1f} s  p95={op['cycle_time_p95']:.1f} s")
print(f"    Sched. adh. : {op['schedule_adherence_mean_s']:.2f} s (mean |t_arrived - t_planned|)")

print(f"\n  Utilization")
print(f"    Average     : {ut['average_pct']:.1f} %")
per = ut['per_agent']
top = sorted(per.items(), key=lambda x: -x[1])[:5]
print(f"    Top agents  : " + "  ".join(f"a{k}={v:.0f}%" for k, v in top))

print(f"\n  Quality")
print(f"    Density p95 : {qu['density_p95']:.1f} agents/m²")
print(f"    Gini        : {qu['gini']:.3f}  (0=equal, 1=one agent does all)")

print(f"\n  Output files")
import os
outdir = os.path.dirname(sys.argv[1])
for fn in sorted(os.listdir(outdir)):
    fp = os.path.join(outdir, fn)
    if os.path.isfile(fp):
        size = os.path.getsize(fp)
        print(f"    {fn:<25} {size:>8,} bytes")

print()
EOF

echo "============================================================"
echo "  Full JSON: ${SUMMARY}"
echo "  Tick CSV : ${RESULTS_DIR}/tick_data.csv"
echo "  Events   : ${RESULTS_DIR}/events.csv"
echo "============================================================"
