"""
repro_check.py — Reproducibility checker for a single run_id.

Usage:
  python3 repro_check.py \
    --run_id full_medium_warehouse_a_s42 \
    --output_dir /tmp/warehouse_runs

Steps:
  1. Back up original kpis.csv.
  2. Delete the run directory and re-run via the bringup launch.
  3. Compare new kpis.csv against the backup.
  4. Assert deltas are within tolerances.
  5. Exit 0 on PASS, exit 1 on any FAIL.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Dict, Optional, Tuple

import yaml


# ── Tolerances ────────────────────────────────────────────────────────────────
TOLERANCES: Dict[str, float] = {
    'throughput': 0.5,
    'cycle_p50': 0.1,
    'schedule_adherence_mean': 0.1,
    'gridlock_count': 0.0,   # must be exact
}


# ── Parsing ───────────────────────────────────────────────────────────────────

_POLICIES = ['full', 'whca_tokens', 'whca_only', 'baseline']
_LOADS = ['medium', 'high', 'low']
_MAPS = ['warehouse_c', 'warehouse_b', 'warehouse_a']


def parse_run_id(run_id: str) -> Optional[Tuple[str, str, str, int]]:
    """Return (policy_tag, map_name, load_tag, seed) or None."""
    for policy in _POLICIES:
        for load in _LOADS:
            for map_name in _MAPS:
                prefix = f'{policy}_{load}_{map_name}_s'
                if run_id.startswith(prefix):
                    seed_str = run_id[len(prefix):]
                    if seed_str.isdigit():
                        return policy, map_name, load, int(seed_str)
    return None


# ── CSV helpers ───────────────────────────────────────────────────────────────

def read_kpis_row(csv_path: str) -> Optional[Dict[str, float]]:
    """Read the last row with non-zero utilization, or the last row."""
    try:
        with open(csv_path) as f:
            rows = list(csv.DictReader(f))
    except Exception as e:
        print(f'[repro] ERROR reading {csv_path}: {e}')
        return None
    if not rows:
        return None
    util_rows = [r for r in rows if float(r.get('utilization_pct', 0) or 0) > 0]
    row = util_rows[-1] if util_rows else rows[-1]
    result: Dict[str, float] = {}
    for key in TOLERANCES:
        try:
            result[key] = float(row.get(key, 0) or 0)
        except ValueError:
            result[key] = 0.0
    return result


# ── Launch helpers ────────────────────────────────────────────────────────────

def wait_for_run_end(run_id: str, timeout_s: float) -> bool:
    received = threading.Event()

    def _spin():
        try:
            import rclpy
            from rclpy.executors import SingleThreadedExecutor
            from std_msgs.msg import String

            rclpy.init(args=None)
            node = rclpy.create_node('_repro_wait')

            def _cb(msg: String):
                if run_id in msg.data:
                    received.set()

            node.create_subscription(String, '/telemetry/run_end', _cb, 10)
            executor = SingleThreadedExecutor()
            executor.add_node(node)

            deadline = time.monotonic() + timeout_s
            while not received.is_set() and time.monotonic() < deadline:
                executor.spin_once(timeout_sec=0.5)

            node.destroy_node()
            try:
                rclpy.shutdown()
            except Exception:
                pass
        except Exception as exc:
            print(f'[repro] rclpy error: {exc}')

    t = threading.Thread(target=_spin, daemon=True)
    t.start()
    t.join(timeout=timeout_s + 5.0)
    return received.is_set()


def find_matrix_yaml(start: Path) -> Optional[Path]:
    """Search up from start for scenarios/experiment_matrix.yaml."""
    for _ in range(6):
        candidate = start / 'scenarios' / 'experiment_matrix.yaml'
        if candidate.exists():
            return candidate
        start = start.parent
    return None


def find_scenario_template(map_name: str, start: Path) -> Optional[Path]:
    for _ in range(6):
        candidate = start / 'scenarios' / 'maps' / f'{map_name}.yaml'
        if candidate.exists():
            return candidate
        start = start.parent
    return None


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run_id', required=True, help='Run ID to check')
    ap.add_argument('--output_dir', default='/tmp/warehouse_runs',
                    help='Root output directory')
    args = ap.parse_args()

    run_id: str = args.run_id
    output_dir: Path = Path(args.output_dir)
    run_dir: Path = output_dir / run_id
    kpis_path: Path = run_dir / 'kpis.csv'

    print(f'[repro] Checking reproducibility for: {run_id}')

    # Parse run_id
    parsed = parse_run_id(run_id)
    if parsed is None:
        print(f'[repro] FAIL: cannot parse run_id {run_id!r}')
        sys.exit(1)
    policy_tag, map_name, load_tag, seed = parsed
    print(f'[repro] policy={policy_tag} load={load_tag} map={map_name} seed={seed}')

    # Read original KPIs
    if not kpis_path.exists():
        print(f'[repro] FAIL: original kpis.csv not found at {kpis_path}')
        sys.exit(1)

    original = read_kpis_row(str(kpis_path))
    if original is None:
        print(f'[repro] FAIL: could not parse original kpis.csv')
        sys.exit(1)

    print('[repro] Original KPIs:')
    for k, v in original.items():
        print(f'  {k} = {v}')

    # Back up and remove run directory
    backup_dir = output_dir / f'{run_id}_repro_backup'
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    shutil.copytree(str(run_dir), str(backup_dir))
    shutil.rmtree(str(run_dir))
    print(f'[repro] Backed up to {backup_dir}, deleted {run_dir}')

    # Find experiment matrix to get run params
    script_dir = Path(__file__).resolve().parent
    matrix_yaml = find_matrix_yaml(script_dir)
    scenario_tpl = find_scenario_template(map_name, script_dir)

    run_duration_s = 120.0
    num_agents = 5
    num_orders = {'low': 10, 'medium': 20, 'high': 40}[load_tag]
    spawn_interval = {'low': 6.0, 'medium': 3.0, 'high': 1.5}[load_tag]
    control_mode = 'active' if policy_tag == 'full' else 'path_only'
    policy_tag_with_load = f'{policy_tag}_{load_tag}'

    scenario_path = '/tmp/repro_run_scenario.yaml'

    # Write per-run scenario YAML if template available
    if scenario_tpl and scenario_tpl.exists():
        with open(scenario_tpl) as f:
            tpl = yaml.safe_load(f)
        import copy
        scenario = copy.deepcopy(tpl)
        scenario.setdefault('scenario', {})['seed'] = seed
        scenario.setdefault('scenario', {})['duration'] = run_duration_s
        scenario.setdefault('orders', {})['rate'] = num_orders
        scenario.setdefault('agents', {})['count'] = num_agents
        scenario.setdefault('metrics', {})['output_dir'] = str(output_dir)
        with open(scenario_path, 'w') as f:
            yaml.dump(scenario, f, default_flow_style=False)
        print(f'[repro] Wrote scenario YAML to {scenario_path}')
    else:
        scenario_path = ''
        print('[repro] WARNING: no scenario template found, using launch defaults')

    # Launch
    cmd = [
        'ros2', 'launch', 'warehouse_bringup', 'bringup.launch.py',
        f'policy_tag:={policy_tag_with_load}',
        f'map_name:={map_name}',
        f'seed:={seed}',
        f'num_agents:={num_agents}',
        f'run_duration_s:={run_duration_s}',
        f'output_dir:={output_dir}',
        f'control_mode:={control_mode}',
        f'use_rviz:=false',
        f'record_bag:=false',
    ]
    if scenario_path:
        cmd.insert(4, f'scenario_file:={scenario_path}')

    print(f'[repro] Launching: {" ".join(cmd[:6])} …')
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=os.setsid,
    )

    time.sleep(10.0)
    if proc.poll() is not None:
        print('[repro] FAIL: launch exited early')
        sys.exit(1)

    timeout_s = run_duration_s + 60.0
    ok = wait_for_run_end(run_id, timeout_s)
    if not ok:
        print('[repro] WARNING: run_end not received within timeout')

    # Kill
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGINT)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass

    time.sleep(2.0)

    # Read new KPIs
    if not kpis_path.exists():
        print(f'[repro] FAIL: new kpis.csv not found at {kpis_path}')
        sys.exit(1)

    new_kpis = read_kpis_row(str(kpis_path))
    if new_kpis is None:
        print('[repro] FAIL: could not parse new kpis.csv')
        sys.exit(1)

    print('\n[repro] New KPIs:')
    for k, v in new_kpis.items():
        print(f'  {k} = {v}')

    # Compare
    all_pass = True
    print('\n[repro] Comparison:')
    for metric, tol in TOLERANCES.items():
        orig_val = original.get(metric, 0.0)
        new_val = new_kpis.get(metric, 0.0)
        delta = abs(new_val - orig_val)
        ok_flag = delta <= tol
        status = 'OK' if ok_flag else 'FAIL'
        print(f'  {metric}: orig={orig_val:.4f} new={new_val:.4f} '
              f'delta={delta:.4f} tol={tol} [{status}]')
        if not ok_flag:
            all_pass = False

    print()
    if all_pass:
        print(f'[repro] PASS')
        # Restore backup
        shutil.rmtree(str(backup_dir), ignore_errors=True)
        sys.exit(0)
    else:
        print(f'[repro] FAIL: metric deltas exceeded tolerance')
        sys.exit(1)


if __name__ == '__main__':
    main()
