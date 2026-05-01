"""
test_determinism — verify that two runs with the same seed produce
identical KPIs within tolerance.

Run via: colcon test --packages-select warehouse_bringup
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional


_DURATION_S = 30
_LAUNCH_TIMEOUT = 120  # wall seconds budget per run
_KPI_COLUMNS = [
    'throughput',
    'cycle_p50',
    'schedule_adherence_mean',
    'gridlock_count',
]
_TOLERANCES = {
    'throughput': 0.01,
    'cycle_p50': 0.05,
    'schedule_adherence_mean': 0.05,
    'gridlock_count': 0,  # exact integer match
}


def _ros2_env() -> dict:
    env = dict(os.environ)
    # Ensure ROS2 is sourced (CI may not source it automatically)
    setup_sh = '/opt/ros/humble/setup.sh'
    if os.path.exists(setup_sh):
        # Source and capture env vars
        result = subprocess.run(
            f'bash -c "source {setup_sh} && env"',
            shell=True, capture_output=True, text=True)
        for line in result.stdout.splitlines():
            if '=' in line:
                k, _, v = line.partition('=')
                env[k] = v
    return env


def run_scenario(seed: int, duration_s: int = _DURATION_S,
                 output_dir: Optional[str] = None) -> dict:
    """
    Launch the full warehouse stack with a fixed seed.
    Wait for run_end, then read kpis.csv and return the KPI dict.
    """
    if output_dir is None:
        output_dir = tempfile.mkdtemp(prefix='wh_det_')

    policy_tag = 'determinism_test'
    run_id = f'{policy_tag}_warehouse_a_s{seed}'
    csv_path = os.path.join(output_dir, run_id, 'kpis.csv')

    cmd = [
        'ros2', 'launch', 'warehouse_bringup', 'bringup.launch.py',
        f'num_agents:=3',
        f'seed:={seed}',
        f'run_duration_s:={duration_s}',
        'use_rviz:=false',
        'record_bag:=false',
        f'policy_tag:={policy_tag}',
        f'output_dir:={output_dir}',
    ]

    env = _ros2_env()
    proc = subprocess.Popen(
        cmd, env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for kpis.csv to appear (signals run_end)
    deadline = time.monotonic() + _LAUNCH_TIMEOUT
    while time.monotonic() < deadline:
        if os.path.exists(csv_path):
            time.sleep(0.5)  # let write flush
            break
        time.sleep(1.0)

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()

    if not os.path.exists(csv_path):
        return {}

    with open(csv_path, newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    return rows[-1] if rows else {}


def _parse_float(val: str) -> float:
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


def test_same_seed_same_kpis():
    with tempfile.TemporaryDirectory(prefix='wh_det_A_') as dir_a, \
         tempfile.TemporaryDirectory(prefix='wh_det_B_') as dir_b:

        run_a = run_scenario(seed=42, output_dir=dir_a)
        run_b = run_scenario(seed=42, output_dir=dir_b)

    assert run_a, 'Run A produced no KPI data'
    assert run_b, 'Run B produced no KPI data'

    passed = True
    for col in _KPI_COLUMNS:
        a_val = _parse_float(run_a.get(col, '0'))
        b_val = _parse_float(run_b.get(col, '0'))
        tol = _TOLERANCES[col]

        if col == 'gridlock_count':
            ok = int(a_val) == int(b_val)
        else:
            ok = abs(a_val - b_val) <= tol

        status = 'PASS' if ok else 'FAIL'
        print(
            f'[determinism] {col}: run_A={a_val} run_B={b_val} '
            f'delta={abs(a_val - b_val):.4f} tol={tol} {status}',
            flush=True)
        if not ok:
            passed = False

    assert passed, (
        'Determinism check failed — two runs with seed=42 produced '
        'different KPIs beyond tolerance')
