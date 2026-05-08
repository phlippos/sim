"""
run_experiments.py — Orchestrator for the ablation experiment matrix.

Usage:
  python3 run_experiments.py --matrix scenarios/experiment_matrix.yaml
  python3 run_experiments.py --matrix scenarios/experiment_matrix.yaml --smoke
  python3 run_experiments.py --matrix scenarios/experiment_matrix.yaml --resume

Run ID format: {policy_tag}_{load_tag}_{map_name}_s{seed}
  e.g.  full_medium_warehouse_a_s42

The orchestrator:
  1. Loads the matrix YAML and builds the full combo list (shuffled with seed 0).
  2. For each combo writes /tmp/run_scenario.yaml (map template + policy + load overrides).
  3. Launches the ROS2 bringup, waits for /telemetry/run_end (timeout = duration + 60 s).
  4. Verifies kpis.csv was written; marks FAILED otherwise.
  5. Prints a progress summary and exits non-zero if any FAILED sentinels exist.
"""

from __future__ import annotations

import argparse
import copy
import csv
import os
import random
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


# ── helpers ───────────────────────────────────────────────────────────────────

def _load_yaml(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def _write_yaml(data: dict, path: str) -> None:
    with open(path, 'w') as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)


def _build_combos(matrix: dict, smoke: bool) -> List[Dict]:
    policies = matrix['policies']
    maps = matrix['maps']
    loads = matrix['loads']
    seeds = matrix['seeds']

    if smoke:
        maps = [maps[0]]
        loads = [next(l for l in loads if l['tag'] == 'medium')]
        seeds = seeds[:2]

    combos = []
    for policy in policies:
        for map_name in maps:
            for load in loads:
                for seed in seeds:
                    combos.append({
                        'policy': policy,
                        'map_name': map_name,
                        'load': load,
                        'seed': seed,
                    })

    random.seed(0)
    random.shuffle(combos)
    return combos


def _run_id(policy_tag: str, load_tag: str, map_name: str, seed: int) -> str:
    # Format: {policy}_{load}_{map}_s{seed}  — parsed by aggregate_results.py
    return f'{policy_tag}_{load_tag}_{map_name}_s{seed}'


def _build_scenario(
    combo: Dict,
    map_template: dict,
    run_duration_s: float,
    num_agents: int,
    output_dir: str,
) -> dict:
    """Merge map template with policy + load overrides into a per-run scenario."""
    scenario = copy.deepcopy(map_template)
    policy = combo['policy']
    load = combo['load']
    seed = combo['seed']
    map_name = combo['map_name']

    # Update scenario metadata
    scenario.setdefault('scenario', {})
    scenario['scenario']['name'] = _run_id(
        policy['tag'], load['tag'], map_name, seed)
    scenario['scenario']['seed'] = seed
    scenario['scenario']['duration'] = run_duration_s
    scenario['scenario']['load_id'] = load['tag']
    scenario['scenario']['policy_id'] = policy['tag']

    # Update agents count
    scenario.setdefault('agents', {})
    scenario['agents']['count'] = num_agents

    # Update load params
    scenario.setdefault('orders', {})
    scenario['orders']['rate'] = load['num_orders']

    # Update policy fields
    scenario.setdefault('policy', {})
    use_orca = policy['use_orca']
    scenario['policy']['avoidance'] = 'orca' if use_orca else 'none'
    scenario['policy']['reservation'] = policy['use_router']
    scenario['policy']['use_tokens'] = policy['use_tokens']
    scenario['policy']['use_router'] = policy['use_router']

    # Update metrics output dir
    scenario.setdefault('metrics', {})
    scenario['metrics']['output_dir'] = output_dir

    return scenario


def _wait_for_completion(output_dir: str, run_id: str, timeout_s: float) -> bool:
    """Poll for kpis.csv instead of subscribing to /telemetry/run_end."""
    csv_path = os.path.join(output_dir, run_id, 'kpis.csv')
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if os.path.exists(csv_path):
            time.sleep(2.0)  # let the writer finish flushing
            return True
        time.sleep(3.0)
    return False


def _run_once(
    combo: Dict,
    map_template: dict,
    matrix: dict,
    scenario_path: str,
    log_prefix: str,
) -> Tuple[bool, Optional[float]]:
    """Execute one experiment run. Returns (success, throughput_or_None)."""
    policy = combo['policy']
    load = combo['load']
    seed = combo['seed']
    map_name = combo['map_name']
    output_dir = matrix['output_dir']
    run_duration_s = float(matrix['run_duration_s'])
    num_agents = int(matrix['num_agents'])

    rid = _run_id(policy['tag'], load['tag'], map_name, seed)
    kpis_path = os.path.join(output_dir, rid, 'kpis.csv')

    # Build and write per-run scenario YAML
    scenario = _build_scenario(
        combo, map_template, run_duration_s, num_agents, output_dir)
    _write_yaml(scenario, scenario_path)

    # Launch command
    cmd = [
        'ros2', 'launch', 'warehouse_bringup', 'bringup.launch.py',
        f'scenario_file:={scenario_path}',
        f'control_mode:={policy["control_mode"]}',
        f'policy_tag:={policy["tag"]}_{load["tag"]}',
        f'map_name:={map_name}',
        f'seed:={seed}',
        f'num_agents:={num_agents}',
        f'run_duration_s:={run_duration_s}',
        f'output_dir:={output_dir}',
        f'num_orders:={load["num_orders"]}',
        f'order_spawn_interval_s:={load["order_spawn_interval_s"]}',
        f'use_router:={str(policy["use_router"]).lower()}',
        f'use_tokens:={str(policy["use_tokens"]).lower()}',
        f'use_orca:={str(policy["use_orca"]).lower()}',
        f'use_rviz:=false',
        f'record_bag:=false',
    ]

    print(f'{log_prefix} launching {rid} — num_orders={load["num_orders"]} '
          f'use_router={policy["use_router"]} use_orca={policy["use_orca"]} …',
          flush=True)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

    # Give launch 10 s to start — if it crashed early mark FAILED
    time.sleep(10.0)
    if proc.poll() is not None:
        print(f'{log_prefix} ERROR: launch exited early for {rid}', flush=True)
        _mark_failed(output_dir, rid)
        return False, None

    # Poll for kpis.csv (includes 2 s grace period after file appears)
    timeout_s = run_duration_s + 60.0
    ok = _wait_for_completion(output_dir, rid, timeout_s)

    # Kill the entire launch process group
    _kill_launch(proc.pid)
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        pass

    if not ok:
        print(f'{log_prefix} WARNING: kpis.csv not found within timeout for {rid}',
              flush=True)
        _mark_failed(output_dir, rid)
        return False, None

    # Read throughput for progress display
    throughput = _read_throughput(kpis_path)
    return True, throughput


def _mark_failed(output_dir: str, rid: str) -> None:
    failed_dir = os.path.join(output_dir, rid)
    os.makedirs(failed_dir, exist_ok=True)
    with open(os.path.join(failed_dir, 'FAILED'), 'w') as f:
        f.write(f'Run {rid} failed at {time.strftime("%Y-%m-%dT%H:%M:%S")}\n')


def _read_throughput(kpis_path: str) -> Optional[float]:
    try:
        with open(kpis_path) as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        if rows:
            return float(rows[-1].get('throughput', 0.0))
    except Exception:
        pass
    return None


def _kill_launch(pid: int) -> None:
    """Kill the launch process group: SIGINT first, SIGKILL after 3 s."""
    try:
        pgid = os.getpgid(pid)
        os.killpg(pgid, signal.SIGINT)
        time.sleep(3.0)
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass  # already dead
    except ProcessLookupError:
        pass


def _count_data_rows(kpis_path: str) -> int:
    try:
        with open(kpis_path) as f:
            reader = csv.DictReader(f)
            return sum(1 for _ in reader)
    except Exception:
        return 0


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description='Warehouse ablation experiment runner')
    ap.add_argument('--matrix', default='scenarios/experiment_matrix.yaml',
                    help='Path to experiment_matrix.yaml')
    ap.add_argument('--smoke', action='store_true',
                    help='Run 1×1×2 subset (warehouse_a, medium, seeds 42+7)')
    ap.add_argument('--resume', action='store_true',
                    help='Skip run_ids whose kpis.csv already exists')
    args = ap.parse_args()

    matrix_path = args.matrix
    if not os.path.isabs(matrix_path):
        # Resolve relative to the script's parent (ros2_ws root)
        script_dir = Path(__file__).resolve().parent.parent
        matrix_path = str(script_dir / matrix_path)

    data = _load_yaml(matrix_path)
    matrix = data['experiment_matrix']
    output_dir = matrix['output_dir']
    os.makedirs(output_dir, exist_ok=True)

    combos = _build_combos(matrix, smoke=args.smoke)
    total = len(combos)

    # Write alongside the scenarios dir so WorldNode's dirname(dirname(path))
    # resolves to the workspace root and finds maps/ correctly.
    scenario_path = str(Path(matrix_path).parent / 'current_run.yaml')
    maps_dir = Path(matrix_path).parent / 'maps'

    # Preload map templates
    map_templates: Dict[str, dict] = {}
    for map_name in matrix['maps']:
        tpl_path = str(maps_dir / f'{map_name}.yaml')
        if os.path.exists(tpl_path):
            map_templates[map_name] = _load_yaml(tpl_path)
        else:
            print(f'WARNING: map template not found: {tpl_path}', flush=True)

    passed = 0
    failed_ids: List[str] = []
    t_start = time.monotonic()

    for idx, combo in enumerate(combos, start=1):
        policy = combo['policy']
        load = combo['load']
        seed = combo['seed']
        map_name = combo['map_name']

        rid = _run_id(policy['tag'], load['tag'], map_name, seed)
        kpis_path = os.path.join(output_dir, rid, 'kpis.csv')
        log = f'[{idx}/{total}]'

        # --resume: skip if kpis.csv already has data
        if args.resume and os.path.exists(kpis_path):
            if _count_data_rows(kpis_path) >= 1:
                throughput = _read_throughput(kpis_path)
                print(
                    f'{log} SKIP {rid} (already done, '
                    f'throughput={throughput:.1f})', flush=True)
                passed += 1
                continue

        if map_name not in map_templates:
            print(f'{log} ERROR: no template for map {map_name}, skipping', flush=True)
            _mark_failed(output_dir, rid)
            failed_ids.append(rid)
            continue

        ok, throughput = _run_once(
            combo, map_templates[map_name], matrix, scenario_path, log)

        if ok:
            passed += 1
            t_str = f'{throughput:.1f}' if throughput is not None else '?'
            print(f'{log} {rid} ✓ throughput={t_str}', flush=True)
        else:
            failed_ids.append(rid)
            print(f'{log} {rid} ✗ FAILED', flush=True)

    elapsed = time.monotonic() - t_start

    # ── Summary ───────────────────────────────────────────────────────────────
    print('\n' + '=' * 60)
    print(f'Experiment summary')
    print(f'  Total runs : {total}')
    print(f'  Passed     : {passed}')
    print(f'  Failed     : {len(failed_ids)}')
    print(f'  Elapsed    : {elapsed / 60:.1f} min')
    print('=' * 60)

    if failed_ids:
        print('\nFailed run IDs:')
        for rid in failed_ids:
            print(f'  {rid}')
        sys.exit(1)


if __name__ == '__main__':
    main()
