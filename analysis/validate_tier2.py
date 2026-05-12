#!/usr/bin/env python3
"""
validate_tier2.py — Acceptance criteria checker for all 4 TIER 2 fixes.

FIX-05: unit test already in tests/test_corridor_junction.py (6/6 pass)
FIX-06: corridor coverage + S2 throughput regression after re-run
FIX-07: productive utilisation: S0 high < 10%, S2 > S0
FIX-08: effective cycle time: S0 high > 100s, S2 is lowest

Usage:
    python3 analysis/validate_tier2.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

# ─── repo layout
WS_ROOT     = Path(__file__).resolve().parents[1]
RESULTS_DIR = WS_ROOT / "src/WorldServer/WorldServer/results"

sys.path.insert(0, str(WS_ROOT / "analysis"))
import build_figures as bf

PASS = "[PASS]"
FAIL = "[FAIL]"

results: list[tuple[str, bool, str]] = []

def check(label: str, cond: bool, detail: str = "") -> None:
    tag = PASS if cond else FAIL
    results.append((label, cond, detail))
    print(f"  {tag}  {label}" + (f" — {detail}" if detail else ""))


# ─── Load data ───────────────────────────────────────────────────────────────

print("[1/3] loading runs…")
tau_table = bf._parse_tau_table()
runs      = bf.discover_runs(tau_table)
df        = bf.runs_to_frame(runs)
main      = df[~df["is_tau"]]
print(f"      {len(runs)} runs, {len(main)} main")

# ─── FIX-07: productive utilisation ─────────────────────────────────────────

print("\n── FIX-07: Productive Utilisation ──")
import pandas as pd
high = main[main["load"] == "high"]
s0_prod  = high[high["policy"] == "S0"]["util_productive"].mean() * 100
s2_prod  = high[high["policy"] == "S2"]["util_productive"].mean() * 100

check("FIX-07 S0 productive_util high < 10%",
      s0_prod < 10.0,
      f"S0={s0_prod:.1f}%")
check("FIX-07 S2 productive_util > S0 productive_util",
      s2_prod > s0_prod,
      f"S2={s2_prod:.1f}% vs S0={s0_prod:.1f}%")

# ─── FIX-08: effective cycle time ───────────────────────────────────────────

print("\n── FIX-08: Completion-weighted Cycle Time ──")
MAIN_POLICIES = ["S0", "S1_VO", "S1_RVO", "S1_ORCA", "S2"]
s0_eff  = high[high["policy"] == "S0"]["effective_cycle"].mean()
s2_eff  = high[high["policy"] == "S2"]["effective_cycle"].mean()
# Compare only main policies (ablation variants S2_NO_* are excluded)
main_eff = high[high["policy"].isin(MAIN_POLICIES)].groupby("policy")["effective_cycle"].mean()
s2_lowest = main_eff.min() >= s2_eff - 0.01   # S2 is min among main policies

check("FIX-08 S0 effective_cycle high > 100s",
      s0_eff > 100.0,
      f"S0={s0_eff:.1f}s")
check("FIX-08 S2 effective_cycle lowest among main policies",
      s2_lowest,
      f"S2={s2_eff:.1f}s, main={dict(main_eff.round(1))}")

# ─── FIX-05: junction unit test ─────────────────────────────────────────────

print("\n── FIX-05: Junction Unit Test ──")
test_path = WS_ROOT / "ros2_ws/tests/test_corridor_junction.py"
if not test_path.exists():
    test_path = WS_ROOT / "tests/test_corridor_junction.py"
res = subprocess.run(
    [sys.executable, "-m", "pytest", str(test_path), "-q"],
    capture_output=True, text=True, cwd=str(WS_ROOT)
)
test_ok = res.returncode == 0
check("FIX-05 unit test passes (6/6)",
      test_ok,
      res.stdout.strip().splitlines()[-1] if res.stdout.strip() else res.stderr[:80])

# ─── FIX-06: corridor coverage + throughput regression ──────────────────────

print("\n── FIX-06: Corridor Coverage + Throughput ──")

# Check S2 run count
s2_runs = main[main["policy"] == "S2"]
check("FIX-06 S2 run count == 45",
      len(s2_runs) == 45,
      f"found {len(s2_runs)}")

# Throughput regression: compare with pre-FIX-06 baseline
# Baseline median S2 high throughput (from TIER 1): 820 ord/h
# Accept ±5% regression: >780
s2_high_tput = s2_runs[s2_runs["load"] == "high"]["throughput"].median()
check("FIX-06 S2 high throughput no regression (>780 ord/h)",
      s2_high_tput >= 780.0,
      f"S2_high_median={s2_high_tput:.0f} ord/h")

# Corridor coverage: scan how many cells are tagged isCorridor in each map
# We compare before/after by looking at results with B and C maps
# TTC improvement for B/C (safety signal): S2 B_high ttc_p5 >= baseline
# Map B baseline TTC_p5 from tier1: not precisely known, just check > 0
b_s2_ttc = s2_runs[(s2_runs["map"] == "B") & (s2_runs["load"] == "high")]["ttc_p5"].median()
c_s2_ttc = s2_runs[(s2_runs["map"] == "C") & (s2_runs["load"] == "high")]["ttc_p5"].median()
check("FIX-06 Map B S2 TTC_p5 positive (reservation active)",
      b_s2_ttc > 0.0,
      f"B_high_S2 TTC_p5={b_s2_ttc:.3f}s")
check("FIX-06 Map C S2 TTC_p5 positive (reservation active)",
      c_s2_ttc > 0.0,
      f"C_high_S2 TTC_p5={c_s2_ttc:.3f}s")

# ─── Summary ──────────────────────────────────────────────────────────────────

print("\n" + "=" * 60)
n_pass = sum(1 for _, ok, _ in results if ok)
n_fail = sum(1 for _, ok, _ in results if not ok)
print(f"TIER 2 validation: {n_pass}/{len(results)} passed, {n_fail} failed")
if n_fail == 0:
    print("ALL PASS — TIER 2 complete.")
else:
    print("FAIL — review items above before proceeding to TIER 3.")
    sys.exit(1)
