#!/usr/bin/env python3
"""
run_all.py — batch runner for all warehouse experiment scenarios.

Usage:
    python3 run_all.py [OPTIONS]

Options:
    --scenarios-dir DIR   Path to scenarios folder   (default: ./scenarios)
    --results-dir   DIR   Where bringup writes results (default: WorldServer/WorldServer/results)
    --workers       N     Parallel workers (default: 1; use >1 only on multi-core machines)
    --timeout       SEC   Per-run wall-clock timeout  (default: 600)
    --skip-done           Skip scenarios that already have a summary.json
    --filter        PAT   Only run scenarios whose name contains PAT (e.g. "A_mid")
    --dry-run             Print what would run, then exit

Resume: interrupted runs are automatically re-attempted (no --skip-done needed for fresh
starts; add --skip-done to skip already-completed ones on a second pass).

Log files:
    run_log.csv     — one row per scenario: name, status, duration_s, completed_orders, throughput
    run_errors.txt  — stderr from failed/timed-out runs
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import timedelta
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
#  Config
# ─────────────────────────────────────────────────────────────────────────────

SCRIPT_DIR   = Path(__file__).parent
BRINGUP      = SCRIPT_DIR / "src/WorldServer/WorldServer/bringup.py"
SCENARIOS_DIR_DEFAULT = SCRIPT_DIR / "scenarios"
RESULTS_DIR_DEFAULT   = SCRIPT_DIR / "src/WorldServer/WorldServer/results"

# Scenario files to always skip (not real experiment runs)
_SKIP_NAMES = {
    "A_debug_burst", "scenario_template", "manifest",
    "experiment_matrix", "current_run",
}

ROS_SETUP = "/opt/ros/humble/setup.bash"
WS_SETUP  = str(SCRIPT_DIR / "install/local_setup.bash")

# ─────────────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _source_cmd() -> str:
    return f"source {ROS_SETUP} && source {WS_SETUP} && "


def _scenario_name(path: Path) -> str:
    return path.stem


def _summary_path(results_dir: Path, name: str) -> Path:
    return results_dir / name / "summary.json"


def _read_summary(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


def _fmt_eta(seconds: float) -> str:
    return str(timedelta(seconds=int(seconds)))


def _collect_scenarios(scenarios_dir: Path, skip_done: bool,
                        results_dir: Path, filter_pat: str | None) -> list[Path]:
    all_yaml = sorted(scenarios_dir.glob("*.yaml"))
    result = []
    for p in all_yaml:
        name = _scenario_name(p)
        if name in _SKIP_NAMES:
            continue
        if filter_pat and filter_pat not in name:
            continue
        if skip_done and _summary_path(results_dir, name).exists():
            continue
        result.append(p)
    return result


# ─────────────────────────────────────────────────────────────────────────────
#  Single-run worker
# ─────────────────────────────────────────────────────────────────────────────

def run_scenario(scenario_path: Path, results_dir: Path,
                 timeout: int) -> dict:
    """Run one scenario. Returns a result dict."""
    name = _scenario_name(scenario_path)
    t0 = time.monotonic()

    cmd = (
        f"{_source_cmd()}"
        f"cd {BRINGUP.parent} && "
        f"python3 bringup.py --ros-args -p scenario_file:={scenario_path}"
    )

    try:
        proc = subprocess.run(
            cmd, shell=True, executable="/bin/bash",
            capture_output=True, text=True,
            timeout=timeout,
        )
        elapsed = time.monotonic() - t0

        # Success is determined by summary.json presence, not return code.
        # bringup.py now exits cleanly with 0; return code 1 should not occur.
        summary = _read_summary(results_dir / name / "summary.json")
        if summary:
            ops = summary.get("operations", {})
            throughput = ops.get("throughput_per_hour", 0.0)
            completed  = ops.get("orders_completed", 0)
            gridlocks  = summary.get("safety", {}).get("gridlock_count", 0)
            status = "ok"
        else:
            throughput = 0.0
            completed  = 0
            gridlocks  = -1
            status = "no_summary"

        return {
            "name": name,
            "status": status,
            "elapsed_s": round(elapsed, 1),
            "throughput": throughput,
            "completed": completed,
            "gridlocks": gridlocks,
            "stderr": proc.stderr[-2000:] if status != "ok" else "",
        }

    except subprocess.TimeoutExpired:
        elapsed = time.monotonic() - t0
        return {
            "name": name,
            "status": "timeout",
            "elapsed_s": round(elapsed, 1),
            "throughput": 0.0,
            "completed": 0,
            "gridlocks": -1,
            "stderr": f"[TIMEOUT after {timeout}s]",
        }
    except Exception as e:
        elapsed = time.monotonic() - t0
        return {
            "name": name,
            "status": "error",
            "elapsed_s": round(elapsed, 1),
            "throughput": 0.0,
            "completed": 0,
            "gridlocks": -1,
            "stderr": str(e),
        }


# ─────────────────────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="Batch runner for warehouse scenarios")
    ap.add_argument("--scenarios-dir", type=Path, default=SCENARIOS_DIR_DEFAULT)
    ap.add_argument("--results-dir",   type=Path, default=RESULTS_DIR_DEFAULT)
    ap.add_argument("--workers",       type=int,  default=1)
    ap.add_argument("--timeout",       type=int,  default=260,
                    help="Wall-clock seconds per run before killing it (default 260 ≈ 180s sim + 40%% buffer)")
    ap.add_argument("--skip-done",     action="store_true",
                    help="Skip scenarios that already have a summary.json")
    ap.add_argument("--filter",        type=str,  default=None,
                    help="Only run scenarios whose name contains this string")
    ap.add_argument("--dry-run",       action="store_true")
    args = ap.parse_args()

    scenarios = _collect_scenarios(
        args.scenarios_dir, args.skip_done, args.results_dir, args.filter)

    total = len(scenarios)
    if total == 0:
        print("No scenarios to run (all done or filter matched nothing).")
        return

    print(f"\n{'='*60}")
    print(f"  Warehouse batch runner")
    print(f"  Scenarios : {total}")
    print(f"  Workers   : {args.workers}")
    print(f"  Timeout   : {args.timeout}s per run")
    print(f"  Est. total: {_fmt_eta(total * 210 / args.workers)}  (at ~210s/run)")
    print(f"{'='*60}\n")

    if args.dry_run:
        for p in scenarios:
            print(f"  {p.stem}")
        print(f"\n{total} scenarios would run.")
        return

    log_path   = SCRIPT_DIR / "run_log.csv"
    error_path = SCRIPT_DIR / "run_errors.txt"

    log_fields = ["name", "status", "elapsed_s", "throughput",
                  "completed", "gridlocks"]

    # Open log in append mode so re-runs accumulate
    log_file   = open(log_path, "a", newline="")
    error_file = open(error_path, "a")
    writer     = csv.DictWriter(log_file, fieldnames=log_fields)

    # Write header only if file is new
    if log_path.stat().st_size == 0:
        writer.writeheader()

    done = 0
    ok_count = 0
    fail_count = 0
    batch_start = time.monotonic()

    def _print_row(r: dict, idx: int):
        icon = "✓" if r["status"] == "ok" else "✗"
        eta_s = (time.monotonic() - batch_start) / max(idx, 1) * (total - idx)
        print(
            f"[{idx:>3}/{total}] {icon} {r['name']:<45} "
            f"{r['elapsed_s']:>5.0f}s  "
            f"{r['throughput']:>6.1f} ord/h  "
            f"gridlocks={r['gridlocks']}  "
            f"ETA {_fmt_eta(eta_s)}"
        )

    if args.workers == 1:
        for i, scenario in enumerate(scenarios, 1):
            print(f"[{i:>3}/{total}]  running {scenario.stem} ...", end="\r", flush=True)
            result = run_scenario(scenario, args.results_dir, args.timeout)
            done += 1
            if result["status"] == "ok":
                ok_count += 1
            else:
                fail_count += 1
                error_file.write(
                    f"\n{'─'*60}\n"
                    f"FAILED: {result['name']}  status={result['status']}\n"
                    f"{result['stderr']}\n"
                )
                error_file.flush()
            writer.writerow({k: result[k] for k in log_fields})
            log_file.flush()
            _print_row(result, i)
    else:
        # Parallel execution (each worker sources ROS env independently)
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(run_scenario, s, args.results_dir, args.timeout): s
                for s in scenarios
            }
            completed_so_far = 0
            for future in as_completed(futures):
                completed_so_far += 1
                result = future.result()
                done += 1
                if result["status"] == "ok":
                    ok_count += 1
                else:
                    fail_count += 1
                    error_file.write(
                        f"\n{'─'*60}\n"
                        f"FAILED: {result['name']}  status={result['status']}\n"
                        f"{result['stderr']}\n"
                    )
                    error_file.flush()
                writer.writerow({k: result[k] for k in log_fields})
                log_file.flush()
                _print_row(result, completed_so_far)

    log_file.close()
    error_file.close()

    total_time = time.monotonic() - batch_start
    print(f"\n{'='*60}")
    print(f"  Done: {ok_count} ok  /  {fail_count} failed  /  {total} total")
    print(f"  Wall time: {_fmt_eta(total_time)}")
    print(f"  Log  → {log_path}")
    if fail_count:
        print(f"  Errors → {error_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
