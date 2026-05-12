#!/usr/bin/env python3
"""
generate_tau_seeds.py — FIX-10: generate τ-sweep scenarios for seeds 123/456/789/1024.

Copies the existing seed42 tau scenarios (T1-T4 × S1_ORCA/S1_RVO/S1_VO) and
replaces the seed and output directory to create 48 new YAML files.
"""
from __future__ import annotations
from pathlib import Path
import re

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "scenarios"
SEEDS = [123, 456, 789, 1024]
TAGS  = ["T1", "T2", "T3", "T4"]
POLS  = ["S1_ORCA", "S1_RVO", "S1_VO"]

created = 0
for tag in TAGS:
    for pol in POLS:
        src = SCENARIOS_DIR / f"tau_{tag}_A_high_{pol}_seed42.yaml"
        if not src.exists():
            print(f"  SKIP (not found): {src.name}")
            continue
        text42 = src.read_text()
        for seed in SEEDS:
            dst = SCENARIOS_DIR / f"tau_{tag}_A_high_{pol}_seed{seed}.yaml"
            if dst.exists():
                print(f"  EXISTS: {dst.name}")
                continue
            new_text = text42
            # Replace scenario name
            new_text = new_text.replace(
                f"tau_{tag}_A_high_{pol}_seed42",
                f"tau_{tag}_A_high_{pol}_seed{seed}"
            )
            # Replace seed value
            new_text = re.sub(r"(\bseed:\s*)42\b", rf"\g<1>{seed}", new_text)
            # Replace output_dir
            new_text = new_text.replace(
                f"results/tau_{tag}_A_high_{pol}_seed42/",
                f"results/tau_{tag}_A_high_{pol}_seed{seed}/"
            )
            dst.write_text(new_text)
            created += 1
            print(f"  created: {dst.name}")

print(f"\nDone — {created} new scenario files.")
