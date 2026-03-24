#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════
#  run_analysis.sh — Generate analysis plots for all scenarios
#
#  Usage:
#    ./run_analysis.sh                          # all results
#    ./run_analysis.sh --filter "A_high"        # only matching
#    ./run_analysis.sh --results results/       # custom dir
#
#  What it does:
#    1. For each scenario folder: runs a Python analysis script
#       that generates PNG plots + kpi_row.csv
#    2. At the end: combines all kpi_row.csv into one master
#       comparison table + generates cross-scenario charts
#
#  Prerequisites:
#    pip install pandas matplotlib numpy
# ═══════════════════════════════════════════════════════════

set -euo pipefail

RESULTS_DIR="${1:-results}"
FILTER="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Find scenario folders ──
FOLDERS=()
for d in "$RESULTS_DIR"/*/; do
    [ "$(basename "$d")" = "logs" ] && continue
    [ ! -f "$d/tick_data.csv" ] && continue
    if [ -n "$FILTER" ]; then
        basename "$d" | grep -q "$FILTER" || continue
    fi
    FOLDERS+=("$d")
done

TOTAL=${#FOLDERS[@]}
if [ "$TOTAL" -eq 0 ]; then
    echo "No scenario folders with tick_data.csv found in $RESULTS_DIR/"
    exit 1
fi

echo "═══════════════════════════════════════════════════════"
echo "  Analysis Runner"
echo "  Results dir:  $RESULTS_DIR"
echo "  Scenarios:    $TOTAL"
echo "  Filter:       ${FILTER:-<all>}"
echo "═══════════════════════════════════════════════════════"

# ── Per-scenario analysis script ──
cat > /tmp/_analyze_one.py << 'PYEOF'
import sys, os, json
import pandas as pd
import numpy as np

# Fix matplotlib backend for headless
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RESULTS_DIR = sys.argv[1]
SCENARIO_NAME = os.path.basename(RESULTS_DIR.rstrip('/'))

# ── Style ──
plt.rcParams.update({
    'figure.figsize': (12, 5), 'figure.dpi': 120,
    'axes.grid': True, 'grid.alpha': 0.3,
    'axes.spines.top': False, 'axes.spines.right': False,
    'font.size': 11, 'axes.titlesize': 13, 'axes.titleweight': 'bold',
})
C = {'primary':'#2563EB','danger':'#DC2626','warning':'#F59E0B',
     'success':'#16A34A','idle':'#94A3B8','exec':'#2563EB','blocked':'#DC2626',
     'collision':'#DC2626','gridlock':'#7C3AED'}

# ── Load ──
tick = pd.read_csv(f'{RESULTS_DIR}/tick_data.csv')
tick['sim_time_min'] = tick['sim_time'] / 60.0

events = pd.read_csv(f'{RESULTS_DIR}/events.csv')
collisions = events[events['event_type']=='collision']
gridlocks = events[events['event_type']=='gridlock']

summary_path = f'{RESULTS_DIR}/summary.json'
summary = json.load(open(summary_path)) if os.path.exists(summary_path) else None

duration_s = tick['sim_time'].max()
final_completed = tick['completed'].iloc[-1]
throughput_hr = final_completed / (duration_s/3600) if duration_s > 0 else 0

# ══════════════════════════════════════
#  1. Collision + Min Distance Timeline
# ══════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 7), sharex=True)
fig.suptitle(f'{SCENARIO_NAME} — Safety', fontsize=14, fontweight='bold')

if len(collisions) > 0:
    cbins = collisions.groupby(collisions['sim_time'].round(0)).size()
    ax1.bar(cbins.index/60, cbins.values, width=1/60, color=C['collision'], alpha=0.7)
ax1.set_ylabel('Collisions / sec')
for _, g in gridlocks.iterrows():
    ax1.axvline(g['sim_time']/60, color=C['gridlock'], alpha=0.5, linestyle='--')

ax2.plot(tick['sim_time_min'], tick['min_dist'], color=C['primary'], alpha=0.5, linewidth=0.5)
ax2.axhline(0, color=C['danger'], linestyle='--', linewidth=1)
ax2.fill_between(tick['sim_time_min'], tick['min_dist'], 0,
                  where=tick['min_dist']<0, color=C['danger'], alpha=0.2)
ax2.set_ylabel('Min Distance (m)')
ax2.set_xlabel('Time (min)')

plt.tight_layout()
plt.savefig(f'{RESULTS_DIR}/safety_timeline.png', bbox_inches='tight', dpi=150)
plt.close()

# ══════════════════════════════════════
#  2. TTC Analysis
# ══════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle(f'{SCENARIO_NAME} — TTC', fontsize=14, fontweight='bold')

ttc_f = tick[tick['min_ttc'] < 1e6]
ax1.scatter(ttc_f['sim_time_min'], ttc_f['min_ttc'], s=2, alpha=0.3, color=C['primary'])
ax1.axhline(0, color=C['danger'], linestyle='--')
ax1.set_ylabel('Min TTC (s)')
ax1.set_xlabel('Time (min)')
ax1.set_ylim(-0.5, min(10, ttc_f['min_ttc'].quantile(0.99)*1.2) if len(ttc_f)>0 else 5)

ttc_sorted = tick['min_ttc'].clip(upper=20).sort_values()
cdf = np.arange(1, len(ttc_sorted)+1) / len(ttc_sorted)
ax2.plot(ttc_sorted, cdf, color=C['primary'], linewidth=2)
ax2.axvline(0, color=C['danger'], linestyle='--', label='TTC=0')
ax2.axhline(0.05, color=C['warning'], linestyle=':', label='p5')
ax2.set_xlabel('TTC (s)'); ax2.set_ylabel('CDF')
ax2.legend(); ax2.set_xlim(-0.5, 10)

plt.tight_layout()
plt.savefig(f'{RESULTS_DIR}/ttc_analysis.png', bbox_inches='tight', dpi=150)
plt.close()

# ══════════════════════════════════════
#  3. Throughput
# ══════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle(f'{SCENARIO_NAME} — Throughput', fontsize=14, fontweight='bold')

ax1.plot(tick['sim_time_min'], tick['completed'], color=C['primary'], linewidth=2)
ax1.set_xlabel('Time (min)'); ax1.set_ylabel('Cumulative Orders')
ax1.annotate(f'{throughput_hr:.0f}/hr', xy=(tick['sim_time_min'].iloc[-1], final_completed),
             fontsize=11, fontweight='bold', color=C['primary'],
             xytext=(-60,-20), textcoords='offset points',
             arrowprops=dict(arrowstyle='->', color=C['primary']))

tick['cdiff'] = tick['completed'].diff().fillna(0)
w = 100
tick['tpm'] = tick['cdiff'].rolling(w).sum() * (60/(w*0.1))
ax2.plot(tick['sim_time_min'], tick['tpm'], color=C['primary'], alpha=0.7)
ax2.axhline(throughput_hr/60, color=C['warning'], linestyle='--', label=f'Avg {throughput_hr/60:.1f}/min')
ax2.set_xlabel('Time (min)'); ax2.set_ylabel('Orders/min'); ax2.legend()

plt.tight_layout()
plt.savefig(f'{RESULTS_DIR}/throughput.png', bbox_inches='tight', dpi=150)
plt.close()

# ══════════════════════════════════════
#  4. Agent States
# ══════════════════════════════════════
fig, ax = plt.subplots(figsize=(14, 4))
ax.stackplot(tick['sim_time_min'],
             tick['num_exec'], tick['num_idle'], tick['num_blocked'],
             labels=['Executing','Idle','Blocked'],
             colors=[C['exec'], C['idle'], C['blocked']], alpha=0.8)
ax.set_xlabel('Time (min)'); ax.set_ylabel('Agents')
ax.set_title(f'{SCENARIO_NAME} — Agent States')
ax.legend(loc='upper right')
plt.tight_layout()
plt.savefig(f'{RESULTS_DIR}/agent_states.png', bbox_inches='tight', dpi=150)
plt.close()

# ══════════════════════════════════════
#  5. Frame Time
# ══════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 4))
fig.suptitle(f'{SCENARIO_NAME} — Frame Time', fontsize=14, fontweight='bold')
ax1.plot(tick['sim_time_min'], tick['frame_time_ms'], color=C['primary'], alpha=0.4, linewidth=0.5)
ax1.axhline(tick['frame_time_ms'].quantile(0.95), color=C['warning'], linestyle='--',
            label=f"p95={tick['frame_time_ms'].quantile(0.95):.1f}ms")
ax1.set_xlabel('Time (min)'); ax1.set_ylabel('ms'); ax1.legend()
ax2.hist(tick['frame_time_ms'], bins=50, color=C['primary'], alpha=0.7, edgecolor='white')
ax2.axvline(tick['frame_time_ms'].quantile(0.95), color=C['warning'], linestyle='--')
ax2.set_xlabel('ms'); ax2.set_ylabel('Count')
plt.tight_layout()
plt.savefig(f'{RESULTS_DIR}/frame_time.png', bbox_inches='tight', dpi=150)
plt.close()

# ══════════════════════════════════════
#  6. Collision Pairs
# ══════════════════════════════════════
if len(collisions) > 10:
    pc = collisions.groupby(['agent_a','agent_b']).size().reset_index(name='count')
    pc = pc.sort_values('count', ascending=False).head(15)
    fig, ax = plt.subplots(figsize=(10, 5))
    labels = [f'{int(r.agent_a)}↔{int(r.agent_b)}' for _,r in pc.iterrows()]
    ax.barh(range(len(pc)), pc['count'].values, color=C['collision'], alpha=0.8)
    ax.set_yticks(range(len(pc))); ax.set_yticklabels(labels)
    ax.set_xlabel('Count'); ax.set_title(f'{SCENARIO_NAME} — Top Collision Pairs')
    ax.invert_yaxis()
    plt.tight_layout()
    plt.savefig(f'{RESULTS_DIR}/collision_pairs.png', bbox_inches='tight', dpi=150)
    plt.close()

# ══════════════════════════════════════
#  7. KPI Row CSV
# ══════════════════════════════════════
row = {
    'scenario': SCENARIO_NAME,
    'collisions': len(collisions),
    'gridlocks': len(gridlocks),
    'ttc_p5': round(tick['min_ttc'].quantile(0.05), 4),
    'min_dist_p5': round(tick['min_dist'].quantile(0.05), 4),
    'throughput_hr': round(throughput_hr, 1),
    'cycle_p95': round(summary['operations']['cycle_time_p95'], 2) if summary else -1,
    'utilization': round(summary['utilization']['average_pct'], 1) if summary else -1,
    'frame_p95_ms': round(tick['frame_time_ms'].quantile(0.95), 2),
    'gini': round(summary['quality']['gini'], 4) if summary else -1,
}
pd.DataFrame([row]).to_csv(f'{RESULTS_DIR}/kpi_row.csv', index=False)

print(f"  ✓ {SCENARIO_NAME}: {len(collisions)} collisions, {throughput_hr:.0f}/hr, 6 plots saved")
PYEOF

# ── Run per-scenario ──
echo ""
PASSED=0
FAILED=0

for FOLDER in "${FOLDERS[@]}"; do
    NAME=$(basename "$FOLDER")
    echo -n "  [$((PASSED+FAILED+1))/$TOTAL] $NAME "
    if python3 /tmp/_analyze_one.py "$FOLDER" 2>/dev/null; then
        PASSED=$((PASSED+1))
    else
        echo "  ✗ FAILED"
        FAILED=$((FAILED+1))
    fi
done

echo ""
echo "Per-scenario: $PASSED passed, $FAILED failed"

# ── Combine all kpi_row.csv into master table ──
echo ""
echo "Generating combined comparison..."

python3 << PYEOF
import os, glob
import pandas as pd
import numpy as np

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RESULTS_DIR = "$RESULTS_DIR"

plt.rcParams.update({
    'figure.figsize': (12, 5), 'figure.dpi': 120,
    'axes.grid': True, 'grid.alpha': 0.3,
    'axes.spines.top': False, 'axes.spines.right': False,
    'font.size': 11, 'axes.titlesize': 13, 'axes.titleweight': 'bold',
})

# Load all kpi rows
rows = []
for f in sorted(glob.glob(f'{RESULTS_DIR}/*/kpi_row.csv')):
    try:
        rows.append(pd.read_csv(f))
    except:
        pass

if not rows:
    print("No kpi_row.csv files found")
    exit(0)

df = pd.concat(rows, ignore_index=True)

# Parse scenario name
parts = df['scenario'].str.split('_', expand=True)
if parts.shape[1] >= 4:
    df['map'] = parts[0]
    df['load'] = parts[1]
    df['policy'] = parts[2]
    df['seed'] = parts[3].str.replace('seed','')

# Save master CSV
df.to_csv(f'{RESULTS_DIR}/all_kpis.csv', index=False)
print(f"  Master CSV: {RESULTS_DIR}/all_kpis.csv ({len(df)} rows)")

# ══════════════════════════════════════
#  Comparison plots
# ══════════════════════════════════════

# Group by map × load, compute mean + std
if 'map' in df.columns and 'load' in df.columns:
    grp = df.groupby(['map','load'])

    # ── 1. Throughput comparison ──
    fig, ax = plt.subplots(figsize=(10, 5))
    pivot_mean = grp['throughput_hr'].mean().unstack()
    pivot_std  = grp['throughput_hr'].std().unstack()

    load_order = ['low','mid','high']
    cols = [c for c in load_order if c in pivot_mean.columns]
    pivot_mean = pivot_mean[cols]
    pivot_std = pivot_std[cols]

    x = np.arange(len(pivot_mean))
    width = 0.25
    colors = ['#93C5FD','#3B82F6','#1D4ED8']

    for i, col in enumerate(cols):
        ax.bar(x + i*width, pivot_mean[col], width, yerr=pivot_std[col],
               label=col.upper(), color=colors[i], capsize=4, edgecolor='white')

    ax.set_xticks(x + width)
    ax.set_xticklabels(pivot_mean.index)
    ax.set_ylabel('Throughput (orders/hr)')
    ax.set_title('S0 Throughput by Map × Load (mean ± std over seeds)')
    ax.legend(title='Load')
    plt.tight_layout()
    plt.savefig(f'{RESULTS_DIR}/comparison_throughput.png', bbox_inches='tight', dpi=150)
    plt.close()
    print(f"  Plot: {RESULTS_DIR}/comparison_throughput.png")

    # ── 2. Collisions comparison ──
    fig, ax = plt.subplots(figsize=(10, 5))
    pivot_mean = grp['collisions'].mean().unstack()
    pivot_std  = grp['collisions'].std().unstack()
    cols = [c for c in load_order if c in pivot_mean.columns]
    pivot_mean = pivot_mean[cols]
    pivot_std = pivot_std[cols]

    for i, col in enumerate(cols):
        ax.bar(x + i*width, pivot_mean[col], width, yerr=pivot_std[col],
               label=col.upper(), color=['#FCA5A5','#EF4444','#B91C1C'][i],
               capsize=4, edgecolor='white')

    ax.set_xticks(x + width)
    ax.set_xticklabels(pivot_mean.index)
    ax.set_ylabel('Collision Events')
    ax.set_title('S0 Collisions by Map × Load')
    ax.legend(title='Load')
    plt.tight_layout()
    plt.savefig(f'{RESULTS_DIR}/comparison_collisions.png', bbox_inches='tight', dpi=150)
    plt.close()
    print(f"  Plot: {RESULTS_DIR}/comparison_collisions.png")

    # ── 3. TTC p5 comparison ──
    fig, ax = plt.subplots(figsize=(10, 5))
    pivot_mean = grp['ttc_p5'].mean().unstack()
    cols = [c for c in load_order if c in pivot_mean.columns]
    pivot_mean = pivot_mean[cols]

    for i, col in enumerate(cols):
        ax.bar(x + i*width, pivot_mean[col], width,
               label=col.upper(), color=['#BBF7D0','#22C55E','#15803D'][i],
               edgecolor='white')

    ax.set_xticks(x + width)
    ax.set_xticklabels(pivot_mean.index)
    ax.set_ylabel('TTC p5 (s)')
    ax.set_title('S0 Time-to-Collision p5 by Map × Load')
    ax.legend(title='Load')
    plt.tight_layout()
    plt.savefig(f'{RESULTS_DIR}/comparison_ttc.png', bbox_inches='tight', dpi=150)
    plt.close()
    print(f"  Plot: {RESULTS_DIR}/comparison_ttc.png")

    # ── 4. Utilization comparison ──
    fig, ax = plt.subplots(figsize=(10, 5))
    pivot_mean = grp['utilization'].mean().unstack()
    cols = [c for c in load_order if c in pivot_mean.columns]
    pivot_mean = pivot_mean[cols]

    for i, col in enumerate(cols):
        ax.bar(x + i*width, pivot_mean[col], width,
               label=col.upper(), color=['#C4B5FD','#8B5CF6','#6D28D9'][i],
               edgecolor='white')

    ax.set_xticks(x + width)
    ax.set_xticklabels(pivot_mean.index)
    ax.set_ylabel('Utilization (%)')
    ax.set_title('S0 Robot Utilization by Map × Load')
    ax.legend(title='Load')
    ax.set_ylim(0, 100)
    plt.tight_layout()
    plt.savefig(f'{RESULTS_DIR}/comparison_utilization.png', bbox_inches='tight', dpi=150)
    plt.close()
    print(f"  Plot: {RESULTS_DIR}/comparison_utilization.png")

# ── Summary table ──
print(f"\n{'='*90}")
print(f"  S0 RESULTS SUMMARY ({len(df)} runs)")
print(f"{'='*90}")
print(f"{'Scenario':<30} {'Coll':>6} {'Grid':>5} {'TTC5':>7} {'Thr/h':>7} {'Cyc95':>7} {'Util%':>6} {'Gini':>6}")
print(f"{'-'*90}")

for _, r in df.sort_values('scenario').iterrows():
    print(f"{r['scenario']:<30} {r['collisions']:>6} {r['gridlocks']:>5.0f} "
          f"{r['ttc_p5']:>7.3f} {r['throughput_hr']:>7.1f} {r['cycle_p95']:>7.1f} "
          f"{r['utilization']:>6.1f} {r['gini']:>6.3f}")

print(f"{'-'*90}")

# Aggregated stats
if 'map' in df.columns:
    print(f"\n  Aggregated (mean ± std across seeds):")
    for (m, l), g in df.groupby(['map','load']):
        print(f"    {m}_{l:<5}: coll={g['collisions'].mean():.0f}±{g['collisions'].std():.0f}  "
              f"thr={g['throughput_hr'].mean():.0f}±{g['throughput_hr'].std():.0f}  "
              f"ttc5={g['ttc_p5'].mean():.3f}  "
              f"util={g['utilization'].mean():.0f}%")

print(f"{'='*90}")
PYEOF

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  ANALYSIS COMPLETE"
echo "═══════════════════════════════════════════════════════"
echo "  Per-scenario plots:  $RESULTS_DIR/*/  (6 PNGs each)"
echo "  Master CSV:          $RESULTS_DIR/all_kpis.csv"
echo "  Comparison plots:    $RESULTS_DIR/comparison_*.png"
echo "═══════════════════════════════════════════════════════"

# Cleanup
rm -f /tmp/_analyze_one.py
