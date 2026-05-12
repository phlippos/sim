#!/usr/bin/env python3
"""
generate_fix14_seeds.py — FIX-14: add seeds {7, 31, 2025, 9999, 31415} for
S0, S1_ORCA, and S2 on the 3×3 main matrix (A/B/C × low/mid/high).

Creates 3 maps × 3 loads × 3 policies × 5 new seeds = 135 scenario YAMLs.
"""
from __future__ import annotations
import re
from pathlib import Path

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "scenarios"

MAPS     = ["A", "B", "C"]
LOADS    = ["low", "mid", "high"]
POLICIES = ["S0", "S1_ORCA", "S2", "S2_NO_RES", "S2_NO_HUN"]
NEW_SEEDS = [7, 31, 2025, 9999, 31415]

created = 0
skipped = 0

for map_id in MAPS:
    for load in LOADS:
        for pol in POLICIES:
            src = SCENARIOS_DIR / f"{map_id}_{load}_{pol}_seed42.yaml"
            if not src.exists():
                print(f"  SKIP (source not found): {src.name}")
                continue
            text42 = src.read_text()
            for seed in NEW_SEEDS:
                name = f"{map_id}_{load}_{pol}_seed{seed}"
                dst  = SCENARIOS_DIR / f"{name}.yaml"
                if dst.exists():
                    skipped += 1
                    continue
                text = text42
                text = text.replace(f"name: {map_id}_{load}_{pol}_seed42", f"name: {name}")
                text = re.sub(r"(\bseed:\s*)42\b", rf"\g<1>{seed}", text)
                text = text.replace(
                    f"output_dir: results/{map_id}_{load}_{pol}_seed42/",
                    f"output_dir: results/{name}/",
                )
                dst.write_text(text)
                created += 1

print(f"\nDone — {created} new scenario files created, {skipped} already existed.")
