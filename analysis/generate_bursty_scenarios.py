#!/usr/bin/env python3
"""
generate_bursty_scenarios.py — FIX-12: create 25 bursty_poisson scenarios.

B_mid × 5 policies × 5 seeds, using bursty_poisson arrival mode.
Copies the existing B_mid scenario structure, changes mode to bursty_poisson,
and adds burst_interval_s / burst_n config fields.
"""
from __future__ import annotations
import re
from pathlib import Path

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "scenarios"
SEEDS    = [42, 123, 456, 789, 1024]
POLICIES = ["S0", "S1_VO", "S1_RVO", "S1_ORCA", "S2"]

# Burst params: burst every 20s, 4 orders/burst
# For rate=40 (B_mid): λ=40/180, burst_rate=4/20=0.2 ord/s > λ=0.222 ord/s
# So λ_bg = max(0, 40/180 - 4/20) = max(0, 0.222-0.200) = 0.022 ord/s → minimal background
# Using burst_n=3, burst_interval=20: burst_rate=3/20=0.15, λ_bg=0.072 ord/s
BURST_INTERVAL_S = 20.0
BURST_N          = 3

created = 0
for pol in POLICIES:
    for seed in SEEDS:
        src_name = f"B_mid_{pol}_seed{seed}"
        dst_name = f"bursty_B_mid_{pol}_seed{seed}"

        src = SCENARIOS_DIR / f"{src_name}.yaml"
        dst = SCENARIOS_DIR / f"{dst_name}.yaml"

        if dst.exists():
            print(f"  EXISTS: {dst.name}")
            continue
        if not src.exists():
            print(f"  SKIP (source not found): {src.name}")
            continue

        text = src.read_text()
        # Replace scenario name
        text = text.replace(f"name: {src_name}", f"name: {dst_name}")
        # Replace mode: poisson → mode: bursty_poisson
        text = re.sub(r"mode:\s*poisson", "mode: bursty_poisson", text)
        # Add burst params after mode line
        text = text.replace(
            "mode: bursty_poisson",
            f"mode: bursty_poisson\n  burst_interval_s: {BURST_INTERVAL_S}\n  burst_n: {BURST_N}"
        )
        # Replace output_dir
        text = text.replace(
            f"output_dir: results/{src_name}/",
            f"output_dir: results/{dst_name}/"
        )

        dst.write_text(text)
        created += 1
        print(f"  created: {dst.name}")

print(f"\nDone — {created} new bursty scenario files.")
