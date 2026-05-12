#!/usr/bin/env python3
"""
verify_repro.py — FIX-15: Reproducibility check.

Runs the A_high_S1_ORCA_seed42 scenario twice (as repro_check_run1 and
repro_check_run2), then asserts that events.csv and agent_positions.csv
are bit-identical across both runs.  Exits 0 on PASS, 1 on FAIL.

Usage (from ros2_ws/):
    python3 analysis/verify_repro.py          # run and clean up
    python3 analysis/verify_repro.py --keep   # preserve temp results dirs
    make verify-repro
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

WS            = Path(__file__).resolve().parents[1]
BRINGUP       = WS / "src/WorldServer/WorldServer/bringup.py"
SCENARIOS_DIR = WS / "scenarios"
RESULTS_DIR   = WS / "src/WorldServer/WorldServer/results"

RUN_NAMES      = ("repro_check_run1", "repro_check_run2")
BASE_SCENARIO  = SCENARIOS_DIR / "A_high_S1_ORCA_seed42.yaml"
FILES_TO_CHECK = ("events.csv", "agent_positions.csv")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def make_repro_yaml(run_name: str) -> Path:
    """Clone base scenario with a different name so WorldNode uses a fresh output dir."""
    text = BASE_SCENARIO.read_text()
    text = text.replace("name: A_high_S1_ORCA_seed42", f"name: {run_name}")
    text = text.replace(
        "output_dir: results/A_high_S1_ORCA_seed42/",
        f"output_dir: results/{run_name}/",
    )
    dst = SCENARIOS_DIR / f"{run_name}.yaml"
    dst.write_text(text)
    return dst


def run_scenario(yaml_path: Path) -> None:
    """Launch bringup.py for a single scenario, matching run_all.py invocation."""
    cmd = (
        f"cd {BRINGUP.parent} && "
        f"python3 bringup.py --ros-args -p scenario_file:={yaml_path}"
    )
    result = subprocess.run(
        cmd, shell=True, executable="/bin/bash",
        capture_output=True, text=True, timeout=300,
    )
    if result.returncode not in (0, None):
        # bringup exits 0 on success; non-zero is unexpected
        print(result.stdout[-2000:] if result.stdout else "")
        print(result.stderr[-2000:] if result.stderr else "", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="FIX-15 reproducibility check")
    parser.add_argument("--keep", action="store_true",
                        help="keep temp scenario YAMLs and result dirs after check")
    args = parser.parse_args()

    print("=" * 62)
    print("  verify-repro — bit-exact reproducibility check")
    print(f"  Scenario: A_high_S1_ORCA_seed42")
    print(f"  Runs: {RUN_NAMES[0]}, {RUN_NAMES[1]}")
    print("=" * 62)

    yaml_paths: list[Path] = []
    result_dirs: list[Path] = []

    try:
        # ── Create temp scenario YAMLs ─────────────────────────────────────
        for name in RUN_NAMES:
            yaml_paths.append(make_repro_yaml(name))
            result_dirs.append(RESULTS_DIR / name)

        # ── Run each scenario sequentially ────────────────────────────────
        for i, (name, yp) in enumerate(zip(RUN_NAMES, yaml_paths), 1):
            print(f"\n[{i}/2] running {name} …", flush=True)
            run_scenario(yp)
            out = RESULTS_DIR / name
            if not (out / "events.csv").exists():
                print(f"  ERROR: results not found at {out}", file=sys.stderr)
                return 1
            print(f"       → results/{name}/  ✓")

        # ── Compare files ─────────────────────────────────────────────────
        print("\n── SHA-256 comparison ──────────────────────────────────────")
        all_match = True
        for fname in FILES_TO_CHECK:
            p1 = RESULTS_DIR / RUN_NAMES[0] / fname
            p2 = RESULTS_DIR / RUN_NAMES[1] / fname
            if not p1.exists() or not p2.exists():
                print(f"  MISSING  {fname}")
                all_match = False
                continue
            h1, h2 = sha256(p1), sha256(p2)
            match = h1 == h2
            tag = "MATCH " if match else "DIFFER"
            print(f"  [{tag}]  {fname}")
            print(f"    run1: {h1}")
            print(f"    run2: {h2}")
            if not match:
                all_match = False

        # ── diff sanity check ──────────────────────────────────────────────
        if all_match:
            for fname in FILES_TO_CHECK:
                p1 = RESULTS_DIR / RUN_NAMES[0] / fname
                p2 = RESULTS_DIR / RUN_NAMES[1] / fname
                diff = subprocess.run(
                    ["diff", str(p1), str(p2)],
                    capture_output=True, text=True,
                )
                if diff.stdout.strip():
                    print(f"\n  WARNING: diff non-empty for {fname}")
                    print(diff.stdout[:500])
                    all_match = False

        print()
        if all_match:
            print("  [PASS]  both runs produce identical events.csv and agent_positions.csv")
            exit_code = 0
        else:
            print("  [FAIL]  outputs differ — simulation is NOT deterministic")
            exit_code = 1

    except Exception as exc:
        print(f"\n  [ERROR]  {exc}", file=sys.stderr)
        exit_code = 1

    finally:
        if not args.keep:
            for yp in yaml_paths:
                yp.unlink(missing_ok=True)
            for rd in result_dirs:
                shutil.rmtree(rd, ignore_errors=True)
        else:
            print("\n  --keep: temp files preserved")
            for yp in yaml_paths:
                print(f"    {yp}")
            for rd in result_dirs:
                print(f"    {rd}/")

    print("=" * 62)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
