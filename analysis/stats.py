#!/usr/bin/env python3
"""
stats.py — Statistical significance tests for the S0→S1→S2 ablation study.

For every (map, load) cell:
  - Bootstrap 95% CI for each policy's throughput (n=5 seeds × 3 maps = 15 per cell)
  - Pairwise Mann-Whitney U + Cliff's delta between all policy combinations
  - Holm-Bonferroni multiple comparison correction per cell

Outputs:
  analysis/stats_summary.csv  — one row per (map, load, policy_a, policy_b)
  analysis/ci_summary.csv     — one row per (map, load, policy) with bootstrap CI
  Prints a summary of significant differences to stdout.

Usage:
  python3 analysis/stats.py
"""
from __future__ import annotations

import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

warnings.filterwarnings("ignore")

WS_ROOT    = Path(__file__).resolve().parents[1]
RESULTS_DIR = WS_ROOT / "src/WorldServer/WorldServer/results"
OUT_DIR    = Path(__file__).resolve().parent

NAME_RE = re.compile(
    r"^(?P<map>[ABC])_(?P<load>low|mid|high)"
    r"_(?P<policy>S0|S1_ORCA|S1_RVO|S1_VO|S2|S2_NO_RES|S2_NO_HUN)"
    r"_seed(?P<seed>\d+)$"
)

POLICY_ORDER = ["S0", "S1_VO", "S1_RVO", "S1_ORCA", "S2"]
LOAD_ORDER   = ["low", "mid", "high"]
MAP_ORDER    = ["A", "B", "C"]
N_BOOTSTRAP  = 2000
RNG          = np.random.default_rng(0)


# ─────────────────────────────────────────────────────────────────────────────
#  Data loading (standalone, mirrors build_figures.py)
# ─────────────────────────────────────────────────────────────────────────────

def load_runs() -> pd.DataFrame:
    records = []
    for d in sorted(RESULTS_DIR.iterdir()):
        if not d.is_dir():
            continue
        sj = d / "summary.json"
        if not sj.exists():
            continue
        m = NAME_RE.match(d.name)
        if not m:
            continue
        try:
            s = json.loads(sj.read_text())
        except Exception:
            continue
        records.append({
            "name":       d.name,
            "map":        m["map"],
            "load":       m["load"],
            "policy":     m["policy"],
            "seed":       int(m["seed"]),
            "throughput": s.get("operations", {}).get("throughput_per_hour", 0.0),
            "ttc_p5":     s.get("safety", {}).get("ttc_p5", 0.0),
            "collisions": s.get("safety", {}).get("collision_count", 0),
            "gridlocks":  s.get("safety", {}).get("gridlock_count", 0),
            "cycle_p50":  s.get("operations", {}).get("cycle_time_p50", 0.0),
        })
    return pd.DataFrame.from_records(records)


# ─────────────────────────────────────────────────────────────────────────────
#  Bootstrap CI
# ─────────────────────────────────────────────────────────────────────────────

def bootstrap_ci(values: np.ndarray, n: int = N_BOOTSTRAP,
                 alpha: float = 0.05) -> tuple[float, float, float]:
    """Return (median, ci_lower, ci_upper) via percentile bootstrap."""
    if values.size == 0:
        return (float("nan"),) * 3
    medians = np.array([
        np.median(RNG.choice(values, size=len(values), replace=True))
        for _ in range(n)
    ])
    lo = float(np.percentile(medians, 100 * alpha / 2))
    hi = float(np.percentile(medians, 100 * (1 - alpha / 2)))
    return float(np.median(values)), lo, hi


# ─────────────────────────────────────────────────────────────────────────────
#  Cliff's delta
# ─────────────────────────────────────────────────────────────────────────────

def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    """Cliff's delta: proportion of (xi > yj) - proportion of (xi < yj)."""
    if x.size == 0 or y.size == 0:
        return float("nan")
    gt = sum(1 for xi in x for yj in y if xi > yj)
    lt = sum(1 for xi in x for yj in y if xi < yj)
    return (gt - lt) / (len(x) * len(y))


# ─────────────────────────────────────────────────────────────────────────────
#  Holm-Bonferroni correction
# ─────────────────────────────────────────────────────────────────────────────

def holm_correct(p_values: list[float]) -> list[float]:
    """Return Holm-corrected p-values (same order as input)."""
    n = len(p_values)
    if n == 0:
        return []
    order = sorted(range(n), key=lambda i: p_values[i])
    corrected = [0.0] * n
    running_max = 0.0
    for rank, idx in enumerate(order):
        c = p_values[idx] * (n - rank)
        running_max = max(running_max, c)
        corrected[idx] = min(running_max, 1.0)
    return corrected


# ─────────────────────────────────────────────────────────────────────────────
#  Main analysis
# ─────────────────────────────────────────────────────────────────────────────

def analyse(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run all tests; return (pairwise_df, ci_df)."""
    policies = [p for p in POLICY_ORDER if p in df["policy"].unique()]

    pair_rows: list[dict] = []
    ci_rows:   list[dict] = []

    for map_id in MAP_ORDER:
        for load in LOAD_ORDER:
            cell = df[(df["map"] == map_id) & (df["load"] == load)]
            if cell.empty:
                continue

            # — CI per policy in this cell
            for pol in policies:
                vals = cell[cell["policy"] == pol]["throughput"].to_numpy()
                med, lo, hi = bootstrap_ci(vals)
                ci_rows.append({
                    "map": map_id, "load": load, "policy": pol,
                    "n": len(vals),
                    "median": round(med, 1),
                    "ci_lower": round(lo, 1),
                    "ci_upper": round(hi, 1),
                })

            # — Pairwise comparisons, collect raw p-values first
            pairs: list[tuple[str, str]] = []
            raw_p: list[float] = []
            u_stats: list[float] = []
            deltas: list[float] = []

            for i, pa in enumerate(policies):
                for pb in policies[i + 1:]:
                    a = cell[cell["policy"] == pa]["throughput"].to_numpy()
                    b = cell[cell["policy"] == pb]["throughput"].to_numpy()
                    if a.size < 2 or b.size < 2:
                        continue
                    try:
                        stat, p = mannwhitneyu(a, b, alternative="two-sided")
                    except Exception:
                        continue
                    pairs.append((pa, pb))
                    raw_p.append(float(p))
                    u_stats.append(float(stat))
                    deltas.append(cliffs_delta(a, b))

            corrected = holm_correct(raw_p)

            for (pa, pb), u, p_raw, p_corr, delta in zip(
                pairs, u_stats, raw_p, corrected, deltas
            ):
                pair_rows.append({
                    "map": map_id, "load": load,
                    "policy_a": pa, "policy_b": pb,
                    "U_stat": round(u, 1),
                    "p_raw": round(p_raw, 4),
                    "p_corrected": round(p_corr, 4),
                    "cliffs_delta": round(delta, 3),
                    "significant": p_corr < 0.05,
                })

    pair_df = pd.DataFrame(pair_rows)
    ci_df   = pd.DataFrame(ci_rows)
    return pair_df, ci_df


# ─────────────────────────────────────────────────────────────────────────────
#  Report helpers
# ─────────────────────────────────────────────────────────────────────────────

def _effect_label(d: float) -> str:
    a = abs(d)
    if a < 0.147:  return "negligible"
    if a < 0.33:   return "small"
    if a < 0.474:  return "medium"
    return "large"


def print_summary(pair_df: pd.DataFrame, ci_df: pd.DataFrame) -> None:
    print("\n══ Bootstrap 95 % CI  (throughput, orders/h) ══")
    pivot = ci_df.pivot_table(
        index=["map", "load"], columns="policy",
        values=["median", "ci_lower", "ci_upper"]
    )
    print(pivot.to_string())

    print("\n══ Significant pairwise differences (Holm p < 0.05) ══")
    sig = pair_df[pair_df["significant"]].copy()
    if sig.empty:
        print("  (none)")
    else:
        sig["effect"] = sig["cliffs_delta"].apply(_effect_label)
        print(sig[["map", "load", "policy_a", "policy_b",
                   "p_corrected", "cliffs_delta", "effect"]].to_string(index=False))

    print("\n══ S2 vs S1_ORCA — all cells ══")
    s2v = pair_df[
        (pair_df["policy_a"].isin(["S1_ORCA", "S2"])) &
        (pair_df["policy_b"].isin(["S1_ORCA", "S2"]))
    ].copy()
    if s2v.empty:
        print("  (no data)")
    else:
        s2v["effect"] = s2v["cliffs_delta"].apply(_effect_label)
        print(s2v[["map", "load", "p_raw", "p_corrected",
                   "cliffs_delta", "effect", "significant"]].to_string(index=False))


# ─────────────────────────────────────────────────────────────────────────────
#  Rapor.md patch — append significance footnotes
# ─────────────────────────────────────────────────────────────────────────────

RAPOR_PATH = WS_ROOT / "analysis/rapor.md"

def patch_rapor(pair_df: pd.DataFrame, ci_df: pd.DataFrame) -> None:
    """Append a stats section to rapor.md (idempotent — replaces previous)."""
    if not RAPOR_PATH.exists():
        return

    text = RAPOR_PATH.read_text()
    marker_start = "\n\n---\n## İstatistiksel Anlamlılık (FIX-01)\n"
    marker_end   = "\n<!-- /FIX-01 -->\n"

    # Remove old block if present
    if marker_start in text:
        start = text.index(marker_start)
        end   = text.index(marker_end, start) + len(marker_end)
        text  = text[:start] + text[end:]

    # Build new block
    lines = [marker_start.strip()]
    lines.append("\n### Bootstrap %95 CI — Throughput (sipariş/saat)\n")

    for load in LOAD_ORDER:
        lines.append(f"\n**{load.capitalize()} yük:**\n")
        sub = ci_df[ci_df["load"] == load]
        if sub.empty:
            continue
        for _, row in sub.sort_values(["map", "policy"]).iterrows():
            lines.append(
                f"- {row['map']}_{load} / {row['policy']}: "
                f"medyan={row['median']:.0f}, "
                f"95%CI=[{row['ci_lower']:.0f}, {row['ci_upper']:.0f}] "
                f"(n={row['n']})\n"
            )

    lines.append("\n### Anlamlı Farklar (Holm düzeltmeli, p<0,05)\n")
    sig = pair_df[pair_df["significant"]].copy()
    if sig.empty:
        lines.append("Mevcut n=5 seed ile hiçbir hücrede anlamlı fark bulunmadı "
                     "(geniş CI'lar örtüşüyor). FIX-14 ile seed sayısını 10'a "
                     "çıkarmak anlamlılık üretebilir.\n")
    else:
        sig["effect"] = sig["cliffs_delta"].apply(_effect_label)
        for _, row in sig.iterrows():
            lines.append(
                f"- **{row['map']}_{row['load']}** "
                f"{row['policy_a']} vs {row['policy_b']}: "
                f"p={row['p_corrected']:.4f}, "
                f"δ={row['cliffs_delta']:.3f} ({row['effect']})\n"
            )

    lines.append("\n### S2 vs S1_ORCA — Throughput high\n")
    s2v = pair_df[
        ((pair_df["policy_a"] == "S1_ORCA") & (pair_df["policy_b"] == "S2")) |
        ((pair_df["policy_a"] == "S2") & (pair_df["policy_b"] == "S1_ORCA"))
    ]
    s2v_high = s2v[s2v["load"] == "high"]
    if s2v_high.empty:
        lines.append("Veri yok.\n")
    else:
        for _, row in s2v_high.iterrows():
            sig_str = "**anlamlı**" if row["significant"] else "anlamsız"
            lines.append(
                f"- {row['map']}_high: "
                f"U={row['U_stat']:.0f}, "
                f"p_düzeltilmiş={row['p_corrected']:.4f} ({sig_str}), "
                f"δ={row['cliffs_delta']:.3f}\n"
            )

    block = "\n".join(lines) + "\n" + marker_end
    RAPOR_PATH.write_text(text + block)
    print(f"\nrapor.md güncellendi: {RAPOR_PATH}")


# ─────────────────────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print(f"[1/3] Koşular yükleniyor: {RESULTS_DIR}")
    df = load_runs()
    main_df = df[df["policy"].isin(POLICY_ORDER)]
    print(f"      {len(df)} koşu, {len(main_df)} ana koşu")

    if main_df.empty:
        print("HATA: Hiç ana koşu bulunamadı. RESULTS_DIR doğru mu?", file=sys.stderr)
        sys.exit(1)

    print("[2/3] Testler çalıştırılıyor…")
    pair_df, ci_df = analyse(main_df)

    out_pairs = OUT_DIR / "stats_summary.csv"
    out_ci    = OUT_DIR / "ci_summary.csv"
    pair_df.to_csv(out_pairs, index=False)
    ci_df.to_csv(out_ci, index=False)
    print(f"      → {out_pairs}")
    print(f"      → {out_ci}")

    print("[3/3] Sonuçlar…")
    print_summary(pair_df, ci_df)
    patch_rapor(pair_df, ci_df)


if __name__ == "__main__":
    main()
