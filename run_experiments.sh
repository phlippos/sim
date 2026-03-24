#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════
#  run_experiments.sh — Run scenarios with ros2 bag recording
#
#  Usage:
#    ./run_experiments.sh                           # all runs
#    ./run_experiments.sh --filter "S0"             # only S0
#    ./run_experiments.sh --filter "A_high_S0"      # specific
#    ./run_experiments.sh --dry-run                 # print only
#    ./run_experiments.sh --no-bag                  # skip recording
#
#  Prerequisites:
#    cd ~/ros2_ws && colcon build --packages-select worldserver
#    source install/setup.bash
# ═══════════════════════════════════════════════════════════

set -euo pipefail

# ── Defaults ──
SCENARIOS_DIR="${SCENARIOS_DIR:-scenarios}"
RESULTS_DIR="${RESULTS_DIR:-results}"
ROS2_WS="${ROS2_WS:-$HOME/ros2_ws}"
LOG_DIR="${RESULTS_DIR}/logs"
FILTER=""
DRY_RUN=false
RECORD_BAG=true
TIMEOUT_BUFFER=120

# Topics to record
BAG_TOPICS=(
    "/world/agents_state"
    "/map"
    "/clock"
    "/tf"
    "/tf_static"
)

# ── Parse args ──
while [[ $# -gt 0 ]]; do
    case "$1" in
        --filter)     FILTER="$2";        shift 2 ;;
        --dry-run)    DRY_RUN=true;       shift ;;
        --no-bag)     RECORD_BAG=false;   shift ;;
        --scenarios)  SCENARIOS_DIR="$2"; shift 2 ;;
        --results)    RESULTS_DIR="$2";   shift 2 ;;
        --help|-h)
            echo "Usage: $0 [--filter PATTERN] [--dry-run] [--no-bag]"
            echo "         [--scenarios DIR] [--results DIR]"
            exit 0 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

# ── Validate ──
if [ ! -d "$SCENARIOS_DIR" ]; then
    echo "ERROR: Scenarios dir not found: $SCENARIOS_DIR"
    echo "Run: python3 generate_scenarios.py --output-dir $SCENARIOS_DIR"
    exit 1
fi

# ── Source ROS2 ──
if [ -f "$ROS2_WS/install/setup.bash" ]; then
    source "$ROS2_WS/install/setup.bash"
    echo "[runner] Sourced $ROS2_WS/install/setup.bash"
else
    echo "WARNING: $ROS2_WS/install/setup.bash not found. Assuming already sourced."
fi

# ── Collect scenario files ──
SCENARIO_FILES=()
for f in "$SCENARIOS_DIR"/*.yaml; do
    [ "$(basename "$f")" = "manifest.yaml" ] && continue
    if [ -n "$FILTER" ]; then
        basename "$f" | grep -q "$FILTER" || continue
    fi
    SCENARIO_FILES+=("$f")
done

TOTAL=${#SCENARIO_FILES[@]}
if [ "$TOTAL" -eq 0 ]; then
    echo "No scenarios found (filter='$FILTER') in $SCENARIOS_DIR/"
    echo ""
    echo "Available files:"
    ls "$SCENARIOS_DIR"/*.yaml 2>/dev/null | head -10 || echo "  (none)"
    exit 1
fi

echo "═══════════════════════════════════════════════════════"
echo "  Experiment Runner"
echo "═══════════════════════════════════════════════════════"
echo "  Scenarios dir:  $SCENARIOS_DIR"
echo "  Results dir:    $RESULTS_DIR"
echo "  Total runs:     $TOTAL"
echo "  Filter:         ${FILTER:-<none>}"
echo "  Record bags:    $RECORD_BAG"
echo "  Bag topics:     ${BAG_TOPICS[*]}"
echo "═══════════════════════════════════════════════════════"

mkdir -p "$RESULTS_DIR" "$LOG_DIR"

# ── Run one scenario ──
run_one() {
    local SCENARIO_FILE="$1"
    local RUN_INDEX="$2"
    local SCENARIO_NAME
    SCENARIO_NAME=$(basename "$SCENARIO_FILE" .yaml)

    local RUN_RESULTS_DIR="$RESULTS_DIR/$SCENARIO_NAME"
    local LOG_FILE="$LOG_DIR/${SCENARIO_NAME}.log"
    local BAG_DIR="$RUN_RESULTS_DIR/bag"

    # Skip if already completed
    if [ -f "$RUN_RESULTS_DIR/summary.json" ]; then
        echo "[$RUN_INDEX/$TOTAL] SKIP $SCENARIO_NAME (already completed)"
        return 0
    fi

    mkdir -p "$RUN_RESULTS_DIR"

    echo ""
    echo "[$RUN_INDEX/$TOTAL] ▶ START  $SCENARIO_NAME"
    echo "  Config:  $SCENARIO_FILE"
    echo "  Output:  $RUN_RESULTS_DIR"
    echo "  Log:     $LOG_FILE"
    echo "  Bag:     $BAG_DIR"

    if $DRY_RUN; then
        echo "  [DRY RUN] Would run worldserver + ros2 bag record"
        return 0
    fi

    local START_TIME
    START_TIME=$(date +%s)

    # Extract sim duration for timeout
    local DURATION
    DURATION=$(python3 -c "
import yaml
with open('$SCENARIO_FILE') as f:
    c = yaml.safe_load(f)
print(c.get('scenario',{}).get('duration', 3600))
" 2>/dev/null || echo "3600")

    local TIMEOUT=$((DURATION + 10))

    # ── Start ros2 bag record in background ──
    local BAG_PID=""
    if $RECORD_BAG; then
        rm -rf "$BAG_DIR"
        ros2 bag record \
            -o "$BAG_DIR" \
            ${BAG_TOPICS[@]} \
            --compression-mode file \
            --compression-format zstd \
            > "$LOG_DIR/${SCENARIO_NAME}_bag.log" 2>&1 &
        BAG_PID=$!
        echo "  Bag PID: $BAG_PID"
        sleep 0.5  # let recorder subscribe before sim starts
    fi

    # ── Run worldserver ──
    timeout "$TIMEOUT" \
        ros2 run WorldServer bringup \
            --ros-args \
            -p scenario_file:="$SCENARIO_FILE" \
        > "$LOG_FILE" 2>&1 \
        || {
            local EXIT_CODE=$?

            # Stop bag recorder
            if [ -n "$BAG_PID" ]; then
                kill -INT "$BAG_PID" 2>/dev/null || true
                wait "$BAG_PID" 2>/dev/null || true
            fi

            if [ $EXIT_CODE -eq 124 ]; then
                echo "  ⚠ TIMEOUT after ${TIMEOUT}s"
            else
                echo "  ✗ FAILED (exit code $EXIT_CODE)"
            fi
            echo "$EXIT_CODE" > "$RUN_RESULTS_DIR/exit_code"
            return $EXIT_CODE
        }

    # ── Stop bag recorder ──
    if [ -n "$BAG_PID" ]; then
        sleep 0.5  # let last messages flush
        kill -INT "$BAG_PID" 2>/dev/null || true
        wait "$BAG_PID" 2>/dev/null || true
        echo "  Bag recording stopped"
    fi

    local END_TIME
    END_TIME=$(date +%s)
    local ELAPSED=$((END_TIME - START_TIME))

    echo "  ✓ DONE   ${ELAPSED}s elapsed"
    echo "0" > "$RUN_RESULTS_DIR/exit_code"

    # ── Verify outputs ──
    local MISSING=""
    [ ! -f "$RUN_RESULTS_DIR/summary.json" ]  && MISSING+=" summary.json"
    [ ! -f "$RUN_RESULTS_DIR/tick_data.csv" ] && MISSING+=" tick_data.csv"
    if $RECORD_BAG; then
        [ ! -d "$BAG_DIR" ] && MISSING+=" bag/"
    fi
    if [ -n "$MISSING" ]; then
        echo "  ⚠ Missing:$MISSING"
    fi

    # ── Print bag info ──
    if $RECORD_BAG && [ -d "$BAG_DIR" ]; then
        local BAG_SIZE
        BAG_SIZE=$(du -sh "$BAG_DIR" 2>/dev/null | cut -f1)
        echo "  Bag size: $BAG_SIZE"
    fi
}

# ── Main loop ──
RUN_INDEX=0
PASSED=0
FAILED=0
SKIPPED=0

for SCENARIO_FILE in "${SCENARIO_FILES[@]}"; do
    RUN_INDEX=$((RUN_INDEX + 1))

    SCENARIO_NAME=$(basename "$SCENARIO_FILE" .yaml)
    if [ -f "$RESULTS_DIR/$SCENARIO_NAME/summary.json" ]; then
        SKIPPED=$((SKIPPED + 1))
        echo "[$RUN_INDEX/$TOTAL] SKIP $SCENARIO_NAME"
        continue
    fi

    if run_one "$SCENARIO_FILE" "$RUN_INDEX"; then
        PASSED=$((PASSED + 1))
    else
        FAILED=$((FAILED + 1))
    fi
done

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  EXPERIMENT COMPLETE"
echo "  Passed:  $PASSED"
echo "  Failed:  $FAILED"
echo "  Skipped: $SKIPPED"
echo "  Total:   $TOTAL"
echo "═══════════════════════════════════════════════════════"

# ── Bag summary ──
if $RECORD_BAG; then
    echo ""
    echo "Bag recordings:"
    TOTAL_BAG_SIZE=$(du -sh "$RESULTS_DIR"/*/bag 2>/dev/null | tail -1 | cut -f1)
    BAG_COUNT=$(find "$RESULTS_DIR" -name "metadata.yaml" -path "*/bag/*" 2>/dev/null | wc -l)
    echo "  Recorded: $BAG_COUNT bags"
    echo "  Total size: $TOTAL_BAG_SIZE (approx)"
    echo ""
    echo "  Replay any run:"
    echo "    ros2 bag play results/<scenario_name>/bag/"
    echo ""
    echo "  Inspect a bag:"
    echo "    ros2 bag info results/<scenario_name>/bag/"
fi

# ── Results summary table ──
echo ""
echo "Results summary:"
python3 << 'PYEOF'
import os, json, glob

results_dir = os.environ.get("RESULTS_DIR", "results")
summaries = sorted(glob.glob(f"{results_dir}/*/summary.json"))

if not summaries:
    print("  No completed runs found.")
    exit(0)

print(f"\n  {'Name':<40} {'Coll':>5} {'Grid':>5} {'Thru/h':>8} {'Cyc95':>7} {'TTC5':>7}")
print("  " + "─" * 74)

for path in summaries:
    name = os.path.basename(os.path.dirname(path))
    with open(path) as f:
        s = json.load(f)
    sa = s.get("safety", {})
    op = s.get("operations", {})
    print(f"  {name:<40} "
          f"{sa.get('collision_count', '?'):>5} "
          f"{sa.get('gridlock_count', '?'):>5} "
          f"{op.get('throughput_per_hour', '?'):>8} "
          f"{op.get('cycle_time_p95', '?'):>7} "
          f"{sa.get('ttc_p5', '?'):>7}")

print(f"\n  Completed: {len(summaries)}")
PYEOF
