"""
aggregate_results.py — Aggregate per-run kpis.csv files into summary statistics.

Usage:
  python3 aggregate_results.py \
    --input /tmp/warehouse_runs \
    --output /tmp/warehouse_runs/aggregated.csv

Output files:
  aggregated.csv   — one row per (policy, map, load); mean/std/CI for each metric
  effect_sizes.csv — Cohen's d (full vs baseline) per (map, load, metric)
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np


# ── Known tokens for run_id parsing ───────────────────────────────────────────

_POLICIES = ['full', 'whca_tokens', 'whca_only', 'baseline']
_LOADS = ['medium', 'high', 'low']   # medium first (avoids ambiguous prefix)
_MAPS = ['warehouse_c', 'warehouse_b', 'warehouse_a']  # longest first

_METRICS = [
    'throughput', 'cycle_p50', 'cycle_p95', 'ttc_p5',
    'min_dist_p5', 'gridlock_count', 'schedule_adherence_mean', 'utilization_pct',
]


# ── Parsing ───────────────────────────────────────────────────────────────────

def parse_run_id(run_id: str) -> Optional[Tuple[str, str, str, int]]:
    """
    Parse run_id of format {policy}_{load}_{map}_s{seed}.
    Returns (policy_tag, map_name, load_tag, seed) or None on failure.
    """
    for policy in _POLICIES:
        for load in _LOADS:
            for map_name in _MAPS:
                prefix = f'{policy}_{load}_{map_name}_s'
                if run_id.startswith(prefix):
                    seed_str = run_id[len(prefix):]
                    if seed_str.isdigit():
                        return policy, map_name, load, int(seed_str)
    return None


# ── Statistics ────────────────────────────────────────────────────────────────

def bootstrap_ci(
    data: np.ndarray,
    stat_fn=np.mean,
    n_resamples: int = 2000,
    ci: float = 0.95,
    rng_seed: int = 0,
) -> Tuple[float, float]:
    rng = np.random.default_rng(rng_seed)
    boot = [
        stat_fn(rng.choice(data, size=len(data), replace=True))
        for _ in range(n_resamples)
    ]
    alpha = (1 - ci) / 2
    return (
        float(np.percentile(boot, alpha * 100)),
        float(np.percentile(boot, (1 - alpha) * 100)),
    )


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    pooled_std = np.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2)
    return float((np.mean(a) - np.mean(b)) / pooled_std) if pooled_std > 0 else 0.0


def interpret_d(d: float) -> str:
    d = abs(d)
    if d < 0.2:
        return 'negligible'
    if d < 0.5:
        return 'small'
    if d < 0.8:
        return 'medium'
    return 'large'


# ── CSV reading ───────────────────────────────────────────────────────────────

def read_kpis(csv_path: str) -> Optional[Dict[str, float]]:
    """Read the accumulator row (highest utilization_pct) from kpis.csv."""
    try:
        with open(csv_path) as f:
            rows = list(csv.DictReader(f))
    except Exception:
        return None
    if not rows:
        return None

    # Prefer row with non-zero utilization_pct (kpi_accumulator row)
    rows_with_util = [r for r in rows if float(r.get('utilization_pct', 0)) > 0]
    row = rows_with_util[-1] if rows_with_util else rows[-1]

    result: Dict[str, float] = {}
    for metric in _METRICS:
        # Map CSV column names to metric names
        col_map = {
            'throughput': 'throughput',
            'cycle_p50': 'cycle_p50',
            'cycle_p95': 'cycle_p95',
            'ttc_p5': 'ttc_p5',
            'min_dist_p5': 'min_dist_p5',
            'gridlock_count': 'gridlock_count',
            'schedule_adherence_mean': 'schedule_adherence_mean',
            'utilization_pct': 'utilization_pct',
        }
        col = col_map.get(metric, metric)
        val_str = row.get(col, '0') or '0'
        try:
            result[metric] = float(val_str)
        except ValueError:
            result[metric] = 0.0
    return result


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', default='/tmp/warehouse_runs',
                    help='Root directory of experiment runs')
    ap.add_argument('--output', default='/tmp/warehouse_runs/aggregated.csv',
                    help='Path for output aggregated.csv')
    args = ap.parse_args()

    input_dir = Path(args.input)
    output_path = Path(args.output)

    # ── Walk all subdirectories and collect kpis.csv files ────────────────────
    records: List[Dict] = []
    failed_runs: List[str] = []

    for entry in sorted(input_dir.iterdir()):
        if not entry.is_dir():
            continue
        run_id = entry.name

        # Skip the aggregated output directory itself
        if run_id in ('aggregated', '.'):
            continue

        # Check for FAILED sentinel
        if (entry / 'FAILED').exists():
            failed_runs.append(run_id)
            print(f'[aggregate] SKIP (FAILED): {run_id}', flush=True)
            continue

        kpis_path = entry / 'kpis.csv'
        if not kpis_path.exists():
            # Also scan one level deeper (in case runs wrote to a sub-dir)
            deeper = list(entry.glob('*/kpis.csv'))
            if deeper:
                kpis_path = deeper[0]
                run_id = kpis_path.parent.name
            else:
                continue

        parsed = parse_run_id(run_id)
        if parsed is None:
            print(f'[aggregate] SKIP (unparseable run_id): {run_id}', flush=True)
            continue

        policy_tag, map_name, load_tag, seed = parsed
        metrics = read_kpis(str(kpis_path))
        if metrics is None:
            print(f'[aggregate] SKIP (empty CSV): {run_id}', flush=True)
            continue

        records.append({
            'run_id': run_id,
            'policy_tag': policy_tag,
            'map_name': map_name,
            'load_tag': load_tag,
            'seed': seed,
            **metrics,
        })

    if not records:
        print('[aggregate] ERROR: no valid records found.', flush=True)
        sys.exit(1)

    print(f'[aggregate] Loaded {len(records)} valid runs '
          f'({len(failed_runs)} failed/skipped)', flush=True)

    # ── Group by (policy, map, load) ──────────────────────────────────────────
    groups: Dict[Tuple, List[Dict]] = {}
    for rec in records:
        key = (rec['policy_tag'], rec['map_name'], rec['load_tag'])
        groups.setdefault(key, []).append(rec)

    # ── Compute statistics ────────────────────────────────────────────────────
    agg_rows: List[Dict] = []
    for (policy_tag, map_name, load_tag), recs in sorted(groups.items()):
        row: Dict = {
            'policy_tag': policy_tag,
            'map_name': map_name,
            'load_tag': load_tag,
        }
        for metric in _METRICS:
            vals = np.array([r[metric] for r in recs], dtype=float)
            if len(vals) == 0:
                row[f'{metric}_mean'] = float('nan')
                row[f'{metric}_std'] = float('nan')
                row[f'{metric}_ci_lo'] = float('nan')
                row[f'{metric}_ci_hi'] = float('nan')
                continue

            row[f'{metric}_mean'] = float(np.mean(vals))
            row[f'{metric}_std'] = float(np.std(vals, ddof=1) if len(vals) > 1 else 0.0)

            if len(vals) >= 2:
                ci_lo, ci_hi = bootstrap_ci(vals)
            else:
                ci_lo = ci_hi = float(np.mean(vals))
            row[f'{metric}_ci_lo'] = ci_lo
            row[f'{metric}_ci_hi'] = ci_hi

        agg_rows.append(row)

    # ── Write aggregated.csv ──────────────────────────────────────────────────
    if not agg_rows:
        print('[aggregate] ERROR: no groups found.', flush=True)
        sys.exit(1)

    fieldnames = ['policy_tag', 'map_name', 'load_tag']
    for metric in _METRICS:
        fieldnames += [
            f'{metric}_mean', f'{metric}_std',
            f'{metric}_ci_lo', f'{metric}_ci_hi',
        ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(agg_rows)

    print(f'[aggregate] wrote {len(agg_rows)} rows → {output_path}', flush=True)

    # ── Compute effect sizes (full vs baseline) ───────────────────────────────
    effect_rows: List[Dict] = []
    map_loads = {(r['map_name'], r['load_tag']) for r in records}

    for (map_name, load_tag) in sorted(map_loads):
        full_recs = [r for r in records
                     if r['policy_tag'] == 'full'
                     and r['map_name'] == map_name
                     and r['load_tag'] == load_tag]
        base_recs = [r for r in records
                     if r['policy_tag'] == 'baseline'
                     and r['map_name'] == map_name
                     and r['load_tag'] == load_tag]

        if not full_recs or not base_recs:
            continue

        for metric in _METRICS:
            a = np.array([r[metric] for r in full_recs], dtype=float)
            b = np.array([r[metric] for r in base_recs], dtype=float)
            d = cohens_d(a, b)
            effect_rows.append({
                'map_name': map_name,
                'load_tag': load_tag,
                'metric': metric,
                'cohens_d': round(d, 4),
                'interpretation': interpret_d(d),
            })

    effect_path = output_path.parent / 'effect_sizes.csv'
    with open(effect_path, 'w', newline='') as f:
        writer = csv.DictWriter(
            f, fieldnames=['map_name', 'load_tag', 'metric', 'cohens_d', 'interpretation'])
        writer.writeheader()
        writer.writerows(effect_rows)

    print(f'[aggregate] wrote {len(effect_rows)} effect sizes → {effect_path}',
          flush=True)

    # ── Sanity checks ─────────────────────────────────────────────────────────
    nan_count = sum(
        1 for row in agg_rows
        for metric in _METRICS
        if row.get(f'{metric}_mean') != row.get(f'{metric}_mean')  # NaN check
    )
    if nan_count > 0:
        print(f'[aggregate] WARNING: {nan_count} NaN values in aggregated.csv',
              flush=True)
    else:
        print('[aggregate] No NaN values — clean aggregation.', flush=True)

    expected_rows = len(_POLICIES) * 3 * 3  # 4 policies × 3 maps × 3 loads = 36
    print(f'[aggregate] Expected {expected_rows} rows, got {len(agg_rows)}',
          flush=True)


if __name__ == '__main__':
    main()
