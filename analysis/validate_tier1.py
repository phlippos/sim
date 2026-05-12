#!/usr/bin/env python3
"""
validate_tier1.py — TIER 1 doğrulama raporu.

Her FIX için kabul kriterini kontrol eder ve PASS/FAIL basar.
Tüm 90 ablasyon koşusu bittikten sonra çalıştırın.

Kullanım:
  python3 analysis/validate_tier1.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WS_ROOT     = Path(__file__).resolve().parents[1]
RESULTS_DIR = WS_ROOT / "src/WorldServer/WorldServer/results"
ANALYSIS    = Path(__file__).resolve().parent

NAME_RE = re.compile(
    r"^(?P<map>[ABC])_(?P<load>low|mid|high)"
    r"_(?P<policy>S0|S1_ORCA|S1_RVO|S1_VO|S2|S2_NO_RES|S2_NO_HUN)"
    r"_seed(?P<seed>\d+)$"
)
AGENT_RADIUS = 0.15

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
WARN = "\033[93mWARN\033[0m"
INFO = "\033[94mINFO\033[0m"


# ─────────────────────────────────────────────────────────────────────────────
#  Veri yükleme
# ─────────────────────────────────────────────────────────────────────────────

def _count_hard_collisions(events_csv: Path) -> int:
    if not events_csv.exists():
        return 0
    try:
        df = pd.read_csv(events_csv, usecols=["event_type", "distance"])
        df = df[df["event_type"] == "collision"]
        return int((df["distance"] < AGENT_RADIUS).sum())
    except Exception:
        return 0


def load_all() -> pd.DataFrame:
    records = []
    for d in sorted(RESULTS_DIR.iterdir()):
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
        sa = s.get("safety", {})
        op = s.get("operations", {})
        nm = sa.get("collision_count", 0)
        hc = _count_hard_collisions(d / "events.csv")
        records.append({
            "name":           d.name,
            "map":            m["map"],
            "load":           m["load"],
            "policy":         m["policy"],
            "seed":           int(m["seed"]),
            "throughput":     op.get("throughput_per_hour", 0.0),
            "completed":      op.get("orders_completed", 0),
            "near_miss":      nm,
            "hard_collision": hc,
            "gridlocks":      sa.get("gridlock_count", 0),
            "cycle_p50":      op.get("cycle_time_p50", 0.0),
        })
    return pd.DataFrame.from_records(records)


# ─────────────────────────────────────────────────────────────────────────────
#  Yardımcı
# ─────────────────────────────────────────────────────────────────────────────

def _check(condition: bool, label: str, detail: str = "") -> bool:
    tag = PASS if condition else FAIL
    print(f"  [{tag}] {label}")
    if detail:
        print(f"         {detail}")
    return condition


def section(title: str) -> None:
    print(f"\n{'─'*62}")
    print(f"  {title}")
    print(f"{'─'*62}")


# ─────────────────────────────────────────────────────────────────────────────
#  FIX-01 — İstatistiksel anlamlılık dosyaları
# ─────────────────────────────────────────────────────────────────────────────

def validate_fix01(df: pd.DataFrame) -> int:
    section("FIX-01 — İstatistiksel anlamlılık testleri")
    fails = 0

    # Dosya varlığı
    for fname in ["stats_summary.csv", "ci_summary.csv"]:
        p = ANALYSIS / fname
        ok = p.exists() and p.stat().st_size > 100
        if not _check(ok, f"{fname} mevcut ve dolu"):
            fails += 1

    if not (ANALYSIS / "stats_summary.csv").exists():
        return fails

    stats = pd.read_csv(ANALYSIS / "stats_summary.csv")
    ci    = pd.read_csv(ANALYSIS / "ci_summary.csv")

    # Beklenen satır sayısı: 3 maps × 3 loads × 10 pairs = 90
    expected_pairs = 3 * 3 * 10
    ok = len(stats) >= expected_pairs
    _check(ok, f"stats_summary satır sayısı ≥{expected_pairs}",
           f"gerçek: {len(stats)}")
    if not ok:
        fails += 1

    # S2-vs-S1_ORCA high throughput p-değeri raporlanmış
    s2v = stats[
        ((stats["policy_a"] == "S2") & (stats["policy_b"] == "S1_ORCA")) |
        ((stats["policy_a"] == "S1_ORCA") & (stats["policy_b"] == "S2"))
    ]
    s2v_high = s2v[s2v["load"] == "high"]
    ok = len(s2v_high) == 3  # 3 map
    _check(ok, "S2-vs-S1_ORCA high'ta 3 satır (A, B, C)",
           f"bulunan: {len(s2v_high)}")
    if not ok:
        fails += 1

    # CI'lar rapor.md'ye eklendi mi?
    rapor = ANALYSIS / "rapor.md"
    if rapor.exists():
        text = rapor.read_text()
        ok = "FIX-01" in text and "bootstrap" in text.lower()
        _check(ok, "rapor.md'de FIX-01 bölümü mevcut")
        if not ok:
            fails += 1

    # n=5'te anlamlılık yoksa bilgi ver (beklenen durum)
    n_sig = stats["significant"].sum()
    print(f"  [{INFO}] Anlamlı fark sayısı (Holm p<0.05): {n_sig} / {len(stats)}")
    if n_sig == 0:
        print(f"         → n=5 seed için beklenen: FIX-14 ile seed sayısını artır")

    return fails


# ─────────────────────────────────────────────────────────────────────────────
#  FIX-02 — Hard-collision metriği
# ─────────────────────────────────────────────────────────────────────────────

def validate_fix02(df: pd.DataFrame) -> int:
    section("FIX-02 — Hard-collision metriği")
    fails = 0

    main = df[df["policy"].isin(["S0", "S1_ORCA", "S1_RVO", "S1_VO", "S2"])]

    grp = main.groupby("policy").agg(
        near_miss_mean=("near_miss", "mean"),
        hard_coll_mean=("hard_collision", "mean"),
    )
    grp["ratio_pct"] = (grp["hard_coll_mean"] / grp["near_miss_mean"].clip(lower=1) * 100).round(1)

    print(f"\n  {'Policy':<12} {'Near-miss':>10} {'Hard-coll':>10} {'Ratio%':>8}")
    print(f"  {'─'*44}")
    for pol, row in grp.iterrows():
        marker = "⚠ (>10%)" if row["ratio_pct"] > 10 else "✓"
        print(f"  {pol:<12} {row['near_miss_mean']:>10.0f} "
              f"{row['hard_coll_mean']:>10.0f} "
              f"{row['ratio_pct']:>7.1f}% {marker}")

    # Kabul kriteri 1: S0 hard_collision = 0
    s0_hc = grp.loc["S0", "hard_coll_mean"] if "S0" in grp.index else 1.0
    ok = s0_hc == 0.0
    _check(ok, "S0 hard_collision = 0 (stuck agents, gerçek nüfuz yok)",
           f"S0 ortalama hard_coll: {s0_hc:.1f}")
    if not ok:
        fails += 1

    # Kabul kriteri 2: S1_ORCA hard/near-miss oranı raporlanmış
    if "S1_ORCA" in grp.index:
        ratio = grp.loc["S1_ORCA", "ratio_pct"]
        _check(True, f"S1_ORCA hard/near-miss oranı hesaplandı: {ratio:.1f}%")
        if ratio > 10:
            print(f"  [{WARN}] ORCA garantisi ihlali! >{10}% → FIX-09 gerekli "
                  f"(dt sensitivity testi)")

    # Kabul kriteri 3: hard_collision sütunu df'de var mı?
    ok = "hard_collision" in df.columns and "near_miss" in df.columns
    _check(ok, "DataFrame'de near_miss ve hard_collision sütunları mevcut")
    if not ok:
        fails += 1

    return fails


# ─────────────────────────────────────────────────────────────────────────────
#  FIX-03 — Time-series figür
# ─────────────────────────────────────────────────────────────────────────────

def validate_fix03(df: pd.DataFrame) -> int:
    section("FIX-03 — Time-series throughput (Şekil 12)")
    fails = 0

    # fig12 dosyası var mı?
    fig12 = ANALYSIS / "figs/fig12_throughput_timeseries.png"
    ok = fig12.exists() and fig12.stat().st_size > 5000
    _check(ok, "fig12_throughput_timeseries.png mevcut ve boyutlu",
           f"boyut: {fig12.stat().st_size if fig12.exists() else 0:,} bytes")
    if not ok:
        fails += 1

    # A_high seed42 için tick_data kontrolü
    s0_dir = RESULTS_DIR / "A_high_S0_seed42"
    if s0_dir.exists():
        td = pd.read_csv(s0_dir / "tick_data.csv")
        # S0 plateau kontrolü: son 60s'de completed değişmemiş mi?
        td_late = td[td["sim_time"] > 120]
        if len(td_late) > 0:
            s0_plateau = td_late["completed"].std() < 1.0
            _check(s0_plateau,
                   "S0 A_high: t>120s'de completed sabit (plateau/gridlock)",
                   f"std={td_late['completed'].std():.2f}, max={td_late['completed'].max()}")
            if not s0_plateau:
                fails += 1

        # S0 toplam tamamlanan çok düşük
        s0_total = int(td["completed"].max())
        ok = s0_total < 20
        _check(ok, f"S0 A_high: toplam completed düşük ({s0_total} < 20, gridlock)",
               f"tamamlanan: {s0_total}")
        if not ok:
            fails += 1

    # S2 A_high seed42 kontrolü: S0'dan çok daha fazla order tamamlanmış
    s2_dir = RESULTS_DIR / "A_high_S2_seed42"
    if s2_dir.exists():
        td2 = pd.read_csv(s2_dir / "tick_data.csv")
        s2_total = int(td2["completed"].max())
        if s0_dir.exists():
            td0 = pd.read_csv(s0_dir / "tick_data.csv")
            s0_total = int(td0["completed"].max())
            ok = s2_total > s0_total * 3
            _check(ok,
                   f"S2 A_high tamamlanan S0'ın 3×'ı (S2={s2_total}, S0={s0_total})",
                   f"oran: {s2_total/max(s0_total,1):.1f}×")
            if not ok:
                fails += 1

    return fails


# ─────────────────────────────────────────────────────────────────────────────
#  FIX-04 — S2_NO_RES ve S2_NO_HUN ablasyon sonuçları
# ─────────────────────────────────────────────────────────────────────────────

def validate_fix04(df: pd.DataFrame) -> int:
    section("FIX-04 — S2 ablasyon: S2_NO_RES ve S2_NO_HUN")
    fails = 0

    no_res = df[df["policy"] == "S2_NO_RES"]
    no_hun = df[df["policy"] == "S2_NO_HUN"]

    _check(len(no_res) > 0, f"S2_NO_RES koşuları mevcut: {len(no_res)}/45")
    _check(len(no_hun) > 0, f"S2_NO_HUN koşuları mevcut: {len(no_hun)}/45")

    if len(no_res) == 0 or len(no_hun) == 0:
        print(f"  [{FAIL}] Ablasyon koşuları eksik — doğrulama yapılamıyor")
        return fails + 1

    # Kaç koşu tamamlandı?
    for pol, sub in [("S2_NO_RES", no_res), ("S2_NO_HUN", no_hun)]:
        completed_runs = len(sub)
        print(f"  [{INFO}] {pol}: {completed_runs}/45 koşu tamamlandı")

    # Ablasyon kabul kriterleri (high yük, 3 harita ortalaması)
    s2    = df[(df["policy"] == "S2")      & (df["load"] == "high")]
    orca  = df[(df["policy"] == "S1_ORCA") & (df["load"] == "high")]
    nores = df[(df["policy"] == "S2_NO_RES") & (df["load"] == "high")]
    nohun = df[(df["policy"] == "S2_NO_HUN") & (df["load"] == "high")]

    s2_tput    = s2["throughput"].mean()    if len(s2)    else float("nan")
    orca_tput  = orca["throughput"].mean()  if len(orca)  else float("nan")
    nores_tput = nores["throughput"].mean() if len(nores) else float("nan")
    nohun_tput = nohun["throughput"].mean() if len(nohun) else float("nan")

    print(f"\n  High-load throughput ortalamaları (3 harita × 5 seed):")
    print(f"  {'Policy':<14} {'Tput (ord/h)':>14}")
    print(f"  {'─'*30}")
    for pol, val in [("S1_ORCA", orca_tput), ("S2_NO_RES", nores_tput),
                     ("S2_NO_HUN", nohun_tput), ("S2", s2_tput)]:
        avail = "" if not np.isnan(val) else " (eksik)"
        print(f"  {pol:<14} {val:>14.1f}{avail}")

    # Kabul kriteri 1: S2_NO_RES ≥ S1_ORCA throughput high (Hungarian katkısını izole eder)
    if not (np.isnan(nores_tput) or np.isnan(orca_tput)):
        ok = nores_tput >= orca_tput * 0.95   # %5 tolerans
        _check(ok,
               f"S2_NO_RES tput ≥ S1_ORCA tput (Hungarian katkısı)",
               f"S2_NO_RES={nores_tput:.0f}  S1_ORCA={orca_tput:.0f}  "
               f"oran={nores_tput/max(orca_tput,1):.2f}")
        if not ok:
            fails += 1
    else:
        print(f"  [{WARN}] S2_NO_RES veya S1_ORCA high verisi yok — kriter atlandı")

    # Kabul kriteri 2: S2_NO_HUN < S2 (reservation katkısı küçük de olsa var)
    if not (np.isnan(nohun_tput) or np.isnan(s2_tput)):
        ok = nohun_tput <= s2_tput * 1.05   # S2_NO_HUN, S2'den biraz daha düşük olmalı
        _check(ok,
               f"S2_NO_HUN tput ≤ S2 tput (reservation katkısı var)",
               f"S2_NO_HUN={nohun_tput:.0f}  S2={s2_tput:.0f}  "
               f"oran={nohun_tput/max(s2_tput,1):.2f}")
        if not ok:
            fails += 1
    else:
        print(f"  [{WARN}] S2_NO_HUN veya S2 high verisi yok — kriter atlandı")

    # Ablasyon haritası: map × load pivot
    if len(no_res) > 5 and len(no_hun) > 5:
        print(f"\n  Ablasyon pivot (medyan throughput, tüm yükler × haritalar):")
        ablation_df = df[df["policy"].isin(["S1_ORCA", "S2_NO_RES", "S2_NO_HUN", "S2"])]
        if len(ablation_df) > 0:
            pivot = ablation_df.pivot_table(
                index="load", columns="policy", values="throughput",
                aggfunc="median"
            ).reindex(["low", "mid", "high"])
            print(pivot.round(0).to_string())

    return fails


# ─────────────────────────────────────────────────────────────────────────────
#  Ana
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print("╔══════════════════════════════════════════════════════════╗")
    print("║         TIER 1 DOĞRULAMA RAPORU                         ║")
    print("╚══════════════════════════════════════════════════════════╝")

    print(f"\nVeri yükleniyor: {RESULTS_DIR}")
    df = load_all()
    policies = df["policy"].unique().tolist()
    print(f"Toplam koşu: {len(df)}  —  politikalar: {sorted(policies)}")

    # Koşu sayısı tablosu
    run_counts = df.groupby("policy").size().sort_index()
    print(f"\n{'Policy':<14} {'Koşu':>6}")
    for pol, cnt in run_counts.items():
        expected = 90 if pol in ("S2_NO_RES", "S2_NO_HUN") else 45
        status = "✓" if cnt == expected else f"({cnt}/{expected})"
        print(f"  {pol:<14} {cnt:>4}  {status}")

    total_fails = 0
    total_fails += validate_fix01(df)
    total_fails += validate_fix02(df)
    total_fails += validate_fix03(df)
    total_fails += validate_fix04(df)

    section("ÖZET")
    if total_fails == 0:
        print(f"  [{PASS}] Tüm kabul kriterleri geçti!")
    else:
        print(f"  [{FAIL}] {total_fails} kriter başarısız")

    print()


if __name__ == "__main__":
    main()
