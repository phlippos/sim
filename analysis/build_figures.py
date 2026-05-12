#!/usr/bin/env python3
"""
build_figures.py — Generate thesis-quality evaluation figures from experiment logs.

Reads every results/<run_name>/{summary.json, tick_data.csv, events.csv} from the
WorldServer results directory and produces the eight figures requested for the
S0/S1/S2 ablation study, plus a markdown report with captions and interpretation.

Output:
    analysis/figs/fig1_throughput.png
    analysis/figs/fig2_safety.png
    ...
    analysis/figs/fig8_seed_variance.png
    analysis/report.md

Usage:
    python3 analysis/build_figures.py
"""
from __future__ import annotations

import json
import re
import warnings
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Optional YAML loader (only required for qualitative figures).
try:
    import yaml
    _HAS_YAML = True
except ImportError:                  # pragma: no cover
    _HAS_YAML = False

warnings.filterwarnings("ignore", category=UserWarning)

# Repository layout
WS_ROOT       = Path(__file__).resolve().parents[1]
RESULTS_DIR   = WS_ROOT / "src/WorldServer/WorldServer/results"
SCENARIOS_DIR = WS_ROOT / "scenarios"
FIGS_DIR      = WS_ROOT / "analysis/figs"
REPORT_PATH   = WS_ROOT / "analysis/report.md"

# Plot style — neutral academic
plt.rcParams.update({
    "font.family":      "DejaVu Sans",
    "font.size":        10,
    "axes.titlesize":   11,
    "axes.labelsize":   10,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "axes.grid":        True,
    "grid.alpha":       0.3,
    "grid.linestyle":   "--",
    "figure.dpi":       110,
    "savefig.dpi":      180,
    "savefig.bbox":     "tight",
})

# Consistent policy colours (colour-blind safe)
POLICY_COLOR = {
    "S0":        "#6C757D",   # neutral grey
    "S1_VO":     "#FFC107",   # amber
    "S1_RVO":    "#FD7E14",   # orange
    "S1_ORCA":   "#0D6EFD",   # blue
    "S2":        "#198754",   # green
    "S2_NO_RES": "#20C997",   # teal  (Hungarian only, no reservation)
    "S2_NO_HUN": "#6F42C1",   # purple (reservation only, no Hungarian)
}
POLICY_ORDER       = ["S0", "S1_VO", "S1_RVO", "S1_ORCA", "S2"]
ABLATION_POLICIES  = ["S0", "S1_ORCA", "S2", "S2_NO_RES", "S2_NO_HUN"]
MAIN_THREE         = ["S0", "S1_ORCA", "S2"]   # for S0→S1→S2 narrative
LOAD_ORDER         = ["low", "mid", "high"]
MAP_ORDER          = ["A", "B", "C", "D"]

# ─────────────────────────────────────────────────────────────────────────────
#  Data loading
# ─────────────────────────────────────────────────────────────────────────────

NAME_RE = re.compile(
    r"^(?P<map>[ABCD])_(?P<load>low|mid|high)"
    r"_(?P<policy>S0|S1_ORCA|S1_RVO|S1_VO|S2|S2_NO_RES|S2_NO_HUN)"
    r"_seed(?P<seed>\d+)$"
)
TAU_RE = re.compile(
    r"^tau_(?P<tag>T\d+)_(?P<map>[ABC])_(?P<load>low|mid|high)_(?P<policy>S1_ORCA|S1_RVO|S1_VO)_seed(?P<seed>\d+)$"
)
DT_RE = re.compile(
    r"^dt(?P<dt_tag>005|0025)_(?P<map>[ABCD])_(?P<load>low|mid|high)"
    r"_(?P<policy>S0|S1_ORCA|S1_RVO|S1_VO|S2|S2_NO_RES|S2_NO_HUN)"
    r"_seed(?P<seed>\d+)$"
)
DT_VALUES = {"005": 0.05, "0025": 0.025}
BURSTY_RE = re.compile(
    r"^bursty_(?P<map>[ABCD])_(?P<load>low|mid|high)"
    r"_(?P<policy>S0|S1_ORCA|S1_RVO|S1_VO|S2|S2_NO_RES|S2_NO_HUN)"
    r"_seed(?P<seed>\d+)$"
)

# tau values come from the scenario YAMLs (parsed once).
def _parse_tau_table() -> dict[str, float]:
    table: dict[str, float] = {}
    for tag in ["T1", "T2", "T3", "T4", "T5"]:
        for pol in ["S1_ORCA", "S1_RVO", "S1_VO"]:
            f = SCENARIOS_DIR / f"tau_{tag}_A_high_{pol}_seed42.yaml"
            if not f.exists():
                continue
            for line in f.read_text().splitlines():
                m = re.match(r"\s*tau:\s*([0-9.]+)", line)
                if m:
                    table[f"{tag}_{pol}"] = float(m.group(1))
                    break
    return table


@dataclass
class RunRow:
    name: str
    map: str
    load: str
    policy: str
    seed: int
    is_tau: bool
    tau_tag: str | None
    tau: float | None
    is_dt: bool
    dt_val: float | None
    is_bursty: bool
    summary: dict
    tick_csv: Path
    events_csv: Path
    positions_csv: Path


def discover_runs(tau_table: dict[str, float]) -> list[RunRow]:
    rows: list[RunRow] = []
    for d in sorted(RESULTS_DIR.iterdir()):
        if not d.is_dir():
            continue
        sj = d / "summary.json"
        if not sj.exists():
            continue
        m = NAME_RE.match(d.name)
        if m:
            rows.append(RunRow(
                name=d.name, map=m["map"], load=m["load"],
                policy=m["policy"], seed=int(m["seed"]),
                is_tau=False, tau_tag=None, tau=None,
                is_dt=False, dt_val=None,
                is_bursty=False,
                summary=json.loads(sj.read_text()),
                tick_csv=d / "tick_data.csv",
                events_csv=d / "events.csv",
                positions_csv=d / "agent_positions.csv",
            ))
            continue
        m = TAU_RE.match(d.name)
        if m:
            tag = m["tag"]
            tau = tau_table.get(f"{tag}_{m['policy']}")
            rows.append(RunRow(
                name=d.name, map=m["map"], load=m["load"],
                policy=m["policy"], seed=int(m["seed"]),
                is_tau=True, tau_tag=tag, tau=tau,
                is_dt=False, dt_val=None,
                is_bursty=False,
                summary=json.loads(sj.read_text()),
                tick_csv=d / "tick_data.csv",
                events_csv=d / "events.csv",
                positions_csv=d / "agent_positions.csv",
            ))
            continue
        m = DT_RE.match(d.name)
        if m:
            rows.append(RunRow(
                name=d.name, map=m["map"], load=m["load"],
                policy=m["policy"], seed=int(m["seed"]),
                is_tau=False, tau_tag=None, tau=None,
                is_dt=True, dt_val=DT_VALUES[m["dt_tag"]],
                is_bursty=False,
                summary=json.loads(sj.read_text()),
                tick_csv=d / "tick_data.csv",
                events_csv=d / "events.csv",
                positions_csv=d / "agent_positions.csv",
            ))
            continue
        m = BURSTY_RE.match(d.name)
        if m:
            rows.append(RunRow(
                name=d.name, map=m["map"], load=m["load"],
                policy=m["policy"], seed=int(m["seed"]),
                is_tau=False, tau_tag=None, tau=None,
                is_dt=False, dt_val=None,
                is_bursty=True,
                summary=json.loads(sj.read_text()),
                tick_csv=d / "tick_data.csv",
                events_csv=d / "events.csv",
                positions_csv=d / "agent_positions.csv",
            ))
    return rows


_AGENT_RADIUS = 0.15   # metres — matches ScenarioConfig agents.radius default


def _count_hard_collisions(events_csv: Path, radius: float = _AGENT_RADIUS) -> int:
    """Count events where centre-to-centre distance < radius (deep overlap).

    events.csv `distance` column is the centre-to-centre distance between the
    two agents at the moment the near-miss event fires.  The existing
    collision_count in summary.json counts events with distance < 2*radius
    (physical contact / near-miss).  This function counts the subset where the
    centres are closer than one radius apart — a much stronger penetration that
    indicates integration error rather than mere contact.
    """
    if not events_csv.exists():
        return 0
    try:
        df = pd.read_csv(events_csv, usecols=["event_type", "distance"])
        df = df[df["event_type"] == "collision"]
        return int((df["distance"] < radius).sum())
    except Exception:
        return 0


def _compute_productive_util(positions_csv: Path) -> float:
    """Fraction of agent-ticks where state==EXECUTING (1) and speed > 0.1 m/s.

    'Productive' distinguishes truly working robots from agents that hold an
    EXECUTING state but are queued/blocked (speed ≈ 0).
    """
    if not positions_csv.exists():
        return float("nan")
    try:
        df = pd.read_csv(positions_csv, usecols=["state", "vx", "vy"])
        speed = np.hypot(df["vx"].to_numpy(), df["vy"].to_numpy())
        productive = (df["state"] == 1) & (speed > 0.1)
        return float(productive.mean())
    except Exception:
        return float("nan")


def runs_to_frame(runs: Iterable[RunRow]) -> pd.DataFrame:
    records = []
    for r in runs:
        s    = r.summary
        op   = s.get("operations",  {})
        sa   = s.get("safety",       {})
        ut   = s.get("utilization",  {})
        qu   = s.get("quality",      {})
        sysm = s.get("system",       {})
        ro   = s.get("routing",      {})
        near_miss      = sa.get("collision_count", 0)
        hard_collision = _count_hard_collisions(r.events_csv)
        # FIX-07: productive utilisation
        util_prod      = _compute_productive_util(r.positions_csv)
        # FIX-08: completion-rate-weighted cycle time
        completed  = int(op.get("orders_completed", 0))
        created    = int(op.get("orders_created",   0))
        cycle_p50  = float(op.get("cycle_time_p50", 0.0))
        comp_rate  = completed / created if created > 0 else 0.0
        eff_cycle  = min(cycle_p50 / comp_rate, 180.0) if comp_rate > 0 else 180.0
        records.append({
            "name":             r.name,
            "map":              r.map,
            "load":             r.load,
            "policy":           r.policy,
            "seed":             r.seed,
            "is_tau":           r.is_tau,
            "tau_tag":          r.tau_tag,
            "tau":              r.tau,
            "is_dt":            r.is_dt,
            "dt_val":           r.dt_val,
            "is_bursty":        r.is_bursty,
            "throughput":       op.get("throughput_per_hour", 0.0),
            "completed":        completed,
            "created":          created,
            "cycle_p50":        cycle_p50,
            "cycle_p95":        float(op.get("cycle_time_p95", 0.0)),
            "queue_p95":        op.get("queue_time_p95", 0.0),
            "sched_adh":        op.get("schedule_adherence_mean_s", 0.0),
            "ttc_p5":           sa.get("ttc_p5", 0.0),
            "ttc_p50":          sa.get("ttc_p50", 0.0),
            "min_dist_p5":      sa.get("min_distance_p5", 0.0),
            "collisions":       near_miss,      # backward-compat alias
            "near_miss":        near_miss,
            "hard_collision":   hard_collision,
            "coll_free":        bool(sa.get("collision_free", False)),
            "gridlocks":        sa.get("gridlock_count", 0),
            "util":             ut.get("average_pct", 0.0),
            "util_productive":  util_prod,
            "completion_rate":  round(comp_rate, 4),
            "effective_cycle":  round(eff_cycle, 1),
            "per_agent":        ut.get("per_agent", {}),
            "gini":             qu.get("gini", 0.0),
            "density_p95":      qu.get("density_p95", 0.0),
            "frame_p50":        sysm.get("frame_time_p50_ms", 0.0),
            "frame_p95":        sysm.get("frame_time_p95_ms", 0.0),
            "frame_p99":        sysm.get("frame_time_p99_ms", 0.0),
            # routing (0 for runs without replan tracking)
            "replan_total":     ro.get("replan_total", 0),
            "replan_stationary":ro.get("replan_stationary", 0),
            "replan_congestion":ro.get("replan_congestion", 0),
            "no_alternative":   ro.get("no_alternative", 0),
            "replan_per_agent_p50": ro.get("replan_per_agent_p50", 0.0),
            "replan_per_agent_max": ro.get("replan_per_agent_max", 0),
        })
    return pd.DataFrame.from_records(records)


def load_tick_data(runs: list[RunRow], policies: list[str]) -> dict[str, np.ndarray]:
    """Concatenate per-tick min_ttc samples per policy (excluding -1 sentinel)."""
    bucket: dict[str, list[np.ndarray]] = {p: [] for p in policies}
    for r in runs:
        if r.is_tau or r.is_dt or r.policy not in policies or not r.tick_csv.exists():
            continue
        try:
            df = pd.read_csv(r.tick_csv, usecols=["min_ttc"])
        except Exception:
            continue
        # -1 = no neighbor; drop it. We want the proximity-event distribution.
        ttc = df["min_ttc"].to_numpy()
        ttc = ttc[ttc >= 0]
        if ttc.size:
            bucket[r.policy].append(ttc)
    return {p: (np.concatenate(v) if v else np.array([])) for p, v in bucket.items()}


# ─────────────────────────────────────────────────────────────────────────────
#  Plot helpers
# ─────────────────────────────────────────────────────────────────────────────

def _grouped_means(df: pd.DataFrame, group: list[str], value: str) -> pd.DataFrame:
    g = df.groupby(group)[value]
    return pd.DataFrame({
        "mean": g.mean(),
        "std":  g.std(ddof=1),
        "n":    g.size(),
    }).reset_index()


def _legend_handles(policies: list[str]):
    return [plt.Rectangle((0, 0), 1, 1, color=POLICY_COLOR[p], label=p) for p in policies]


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 1 — Throughput
# ─────────────────────────────────────────────────────────────────────────────

def fig1_throughput(df: pd.DataFrame) -> dict:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(MAIN_THREE)]
    agg = _grouped_means(sub, ["load", "policy"], "throughput")

    width = 0.25
    x_base = np.arange(len(LOAD_ORDER))
    for i, pol in enumerate(MAIN_THREE):
        means, stds = [], []
        for l in LOAD_ORDER:
            sel = agg[(agg["load"] == l) & (agg["policy"] == pol)]
            means.append(float(sel["mean"].iloc[0]) if not sel.empty else 0.0)
            stds.append(float(sel["std"].iloc[0])  if not sel.empty else 0.0)
        ax.bar(x_base + (i - 1) * width, means, width=width,
               yerr=stds, capsize=3,
               color=POLICY_COLOR[pol], label=pol, edgecolor="black", linewidth=0.5)

    ax.set_xticks(x_base)
    ax.set_xticklabels(LOAD_ORDER)
    ax.set_xlabel("Order arrival load")
    ax.set_ylabel("Throughput (orders / hour)")
    ax.set_title("Figure 1 — Throughput across S0 → S1 → S2 (mean ± 1σ over maps × seeds)")
    ax.legend(frameon=False)
    fig.savefig(FIGS_DIR / "fig1_throughput.png")
    plt.close(fig)

    # Returns a small numeric digest for the report
    return {
        "table": agg.pivot(index="load", columns="policy", values="mean")
                    .reindex(LOAD_ORDER)[MAIN_THREE].round(0).to_dict(),
    }


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 2 — TTC CDF & collision-free rate
# ─────────────────────────────────────────────────────────────────────────────

def fig2_safety(df: pd.DataFrame, ttc_samples: dict[str, np.ndarray]) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))

    # Left: CDF of per-tick min_ttc
    ax = axes[0]
    for pol in MAIN_THREE:
        x = ttc_samples.get(pol, np.array([]))
        if x.size == 0:
            continue
        x_sorted = np.sort(x)
        cdf = np.arange(1, len(x_sorted) + 1) / len(x_sorted)
        ax.plot(x_sorted, cdf, color=POLICY_COLOR[pol], lw=2, label=pol)
    ax.set_xlim(0, 5)
    ax.set_xlabel("Minimum TTC at tick (s)")
    ax.set_ylabel("Cumulative probability")
    ax.set_title("(a) Per-tick TTC distribution")
    ax.axvline(1.0, color="red", ls=":", lw=1, alpha=0.6, label="1 s threshold")
    ax.legend(frameon=False, loc="lower right")

    # Right: near-miss count vs hard-collision count, stacked bar per policy
    ax2 = axes[1]
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(POLICY_ORDER)]
    nm_mean   = sub.groupby("policy")["near_miss"].mean().reindex(POLICY_ORDER)
    hc_mean   = sub.groupby("policy")["hard_collision"].mean().reindex(POLICY_ORDER)
    rate      = sub.groupby("policy")["coll_free"].mean().reindex(POLICY_ORDER) * 100

    x = np.arange(len(POLICY_ORDER))
    ax2.bar(x, nm_mean, color=[POLICY_COLOR[p] for p in POLICY_ORDER],
            edgecolor="black", linewidth=0.5, alpha=0.55, label="near-miss")
    ax2.bar(x, hc_mean, color=[POLICY_COLOR[p] for p in POLICY_ORDER],
            edgecolor="black", linewidth=0.8, label="hard-collision")
    ax2.set_xticks(x)
    ax2.set_xticklabels(POLICY_ORDER, rotation=15)
    ax2.set_ylabel("Mean events per run")
    ax2.set_title("(b) Near-miss vs hard-collision (annot: coll-free %)")
    for xi, p in zip(x, POLICY_ORDER):
        ax2.text(xi, nm_mean[p] + 30, f"{rate[p]:.0f}%",
                 ha="center", va="bottom", fontsize=8)
    ax2.legend(frameon=False, fontsize=8)

    fig.suptitle("Figure 2 — Safety: TTC distribution and collision metrics", y=1.02)
    fig.savefig(FIGS_DIR / "fig2_safety.png")
    plt.close(fig)
    return {"collision_free_rate_pct": rate.round(1).to_dict(),
            "mean_near_miss":          nm_mean.round(0).to_dict(),
            "mean_hard_collision":     hc_mean.round(0).to_dict()}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 3 — Gridlock
# ─────────────────────────────────────────────────────────────────────────────

def fig3_gridlock(df: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(POLICY_ORDER)]

    # Left: total gridlocks per policy
    ax = axes[0]
    tot = sub.groupby("policy")["gridlocks"].sum().reindex(POLICY_ORDER)
    ax.bar(np.arange(len(tot)), tot,
           color=[POLICY_COLOR[p] for p in POLICY_ORDER],
           edgecolor="black", linewidth=0.5)
    ax.set_xticks(np.arange(len(tot))); ax.set_xticklabels(POLICY_ORDER, rotation=15)
    ax.set_ylabel("Σ gridlock events  (over 45 runs / policy)")
    ax.set_title("(a) Total gridlock events")

    # Right: per map for the three head-line policies
    ax = axes[1]
    width = 0.25
    x_base = np.arange(len(MAP_ORDER))
    for i, pol in enumerate(MAIN_THREE):
        vals = [sub[(sub["map"] == mp) & (sub["policy"] == pol)]["gridlocks"].sum()
                for mp in MAP_ORDER]
        ax.bar(x_base + (i - 1) * width, vals, width=width,
               color=POLICY_COLOR[pol], label=pol,
               edgecolor="black", linewidth=0.5)
    ax.set_xticks(x_base); ax.set_xticklabels(MAP_ORDER)
    ax.set_xlabel("Map")
    ax.set_ylabel("Σ gridlock events")
    ax.set_title("(b) Gridlocks by map (S0 vs S1_ORCA vs S2)")
    ax.legend(frameon=False)

    fig.suptitle("Figure 3 — Doorway / corridor deadlocks", y=1.02)
    fig.savefig(FIGS_DIR / "fig3_gridlock.png")
    plt.close(fig)
    return {"total_gridlocks_per_policy": tot.to_dict()}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 4 — Cycle time p50 / p95
# ─────────────────────────────────────────────────────────────────────────────

def fig4_cycle_time(df: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=False)
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(MAIN_THREE)]

    for ax, metric, title in zip(
        axes,
        ["cycle_p50", "cycle_p95"],
        ["(a) Cycle time p50", "(b) Cycle time p95 (tail)"],
    ):
        # one box per (load, policy)
        positions, labels, data, colors = [], [], [], []
        pos = 0
        for load in LOAD_ORDER:
            for pol in MAIN_THREE:
                vals = sub[(sub["load"] == load) & (sub["policy"] == pol)][metric].values
                if vals.size == 0:
                    continue
                data.append(vals)
                positions.append(pos)
                colors.append(POLICY_COLOR[pol])
                pos += 1
            pos += 1   # gap between load groups
            labels.append(load)

        bp = ax.boxplot(data, positions=positions, widths=0.7, patch_artist=True,
                        medianprops={"color": "black", "lw": 1.2})
        for patch, c in zip(bp["boxes"], colors):
            patch.set_facecolor(c); patch.set_alpha(0.85); patch.set_edgecolor("black")

        # tick labels at the centre of each load group
        group_size = len(MAIN_THREE) + 1
        ax.set_xticks([group_size * i + 1 for i in range(len(LOAD_ORDER))])
        ax.set_xticklabels(LOAD_ORDER)
        ax.set_xlabel("Load")
        ax.set_ylabel("Cycle time (s)")
        ax.set_title(title)

    axes[0].legend(handles=_legend_handles(MAIN_THREE), frameon=False, loc="upper left")
    fig.suptitle("Figure 4 — Order cycle time: median and tail latency", y=1.02)
    fig.savefig(FIGS_DIR / "fig4_cycle_time.png")
    plt.close(fig)
    return {}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 5 — Fairness
# ─────────────────────────────────────────────────────────────────────────────

def fig5_fairness(df: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(POLICY_ORDER)]
    x   = np.arange(len(POLICY_ORDER))

    # (a) Gini boxplot per policy
    ax = axes[0]
    data = [sub[sub["policy"] == p]["gini"].values for p in POLICY_ORDER]
    bp = ax.boxplot(data, labels=POLICY_ORDER, patch_artist=True,
                    medianprops={"color": "black", "lw": 1.2})
    for patch, p in zip(bp["boxes"], POLICY_ORDER):
        patch.set_facecolor(POLICY_COLOR[p]); patch.set_alpha(0.85)
    ax.set_ylabel("Gini coefficient (utilisation)")
    ax.set_title("(a) Workload distribution (Gini)")
    ax.tick_params(axis="x", rotation=15)

    # (b) FIX-07 — Productive utilisation: state==EXECUTING & speed > 0.1 m/s
    ax2 = axes[1]
    prod_vals  = sub.groupby("policy")["util_productive"]
    prod_mean  = prod_vals.mean().reindex(POLICY_ORDER).fillna(0) * 100
    prod_std   = prod_vals.std(ddof=1).reindex(POLICY_ORDER).fillna(0) * 100
    ax2.bar(x, prod_mean, yerr=prod_std, capsize=3,
            color=[POLICY_COLOR[p] for p in POLICY_ORDER],
            edgecolor="black", linewidth=0.5)
    ax2.set_xticks(x); ax2.set_xticklabels(POLICY_ORDER, rotation=15)
    ax2.set_ylabel("Productive utilisation (%)")
    ax2.set_title("(b) Productive utilisation\n(state=EXEC & v > 0.1 m/s)")

    # (c) Schedule adherence (mean seconds; lower = closer to schedule)
    ax3 = axes[2]
    means = sub.groupby("policy")["sched_adh"].mean().reindex(POLICY_ORDER)
    stds  = sub.groupby("policy")["sched_adh"].std(ddof=1).reindex(POLICY_ORDER)
    ax3.bar(x, means, yerr=stds, capsize=3,
            color=[POLICY_COLOR[p] for p in POLICY_ORDER],
            edgecolor="black", linewidth=0.5)
    ax3.set_xticks(x); ax3.set_xticklabels(POLICY_ORDER, rotation=15)
    ax3.set_ylabel("Schedule-adherence mean (s)")
    ax3.set_title("(c) Mean lateness vs scheduled finish")

    fig.suptitle(
        "Figure 5 — Fairness, productive utilisation and schedule adherence", y=1.02)
    fig.savefig(FIGS_DIR / "fig5_fairness.png")
    plt.close(fig)
    return {"mean_gini":        means.round(2).to_dict(),
            "prod_util_pct":    prod_mean.round(1).to_dict()}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 6 — Runtime performance
# ─────────────────────────────────────────────────────────────────────────────

def fig6_runtime(df: pd.DataFrame) -> dict:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(POLICY_ORDER)]
    metrics = [("frame_p50", "p50"), ("frame_p95", "p95"), ("frame_p99", "p99")]
    width = 0.25
    x_base = np.arange(len(POLICY_ORDER))
    for i, (col, label) in enumerate(metrics):
        means = sub.groupby("policy")[col].mean().reindex(POLICY_ORDER)
        ax.bar(x_base + (i - 1) * width, means, width=width,
               label=label, edgecolor="black", linewidth=0.5,
               color=plt.cm.Greys(0.4 + 0.25 * i))
    ax.set_xticks(x_base); ax.set_xticklabels(POLICY_ORDER, rotation=15)
    ax.set_ylabel("Frame time (ms)")
    ax.set_title("Figure 6 — Tick frame time by policy (mean over runs)")
    ax.legend(frameon=False, title="Quantile")
    ax.axhline(100.0, color="red", ls=":", lw=1, alpha=0.6)
    ax.text(len(POLICY_ORDER)-1, 100, " real-time budget @10 Hz",
            color="red", va="bottom", fontsize=8)
    fig.savefig(FIGS_DIR / "fig6_runtime.png")
    plt.close(fig)
    return {}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 7 — Ablation (avoidance choice + tau sweep)
# ─────────────────────────────────────────────────────────────────────────────

def fig7_ablation(df: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))

    # (a) Avoidance ablation: holding load & seed structure fixed, sweep policy
    ax = axes[0]
    main = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(POLICY_ORDER)]
    means = main.groupby("policy")["throughput"].mean().reindex(POLICY_ORDER)
    stds  = main.groupby("policy")["throughput"].std(ddof=1).reindex(POLICY_ORDER)
    x = np.arange(len(POLICY_ORDER))
    ax.bar(x, means, yerr=stds, capsize=3,
           color=[POLICY_COLOR[p] for p in POLICY_ORDER],
           edgecolor="black", linewidth=0.5)
    ax.set_xticks(x); ax.set_xticklabels(POLICY_ORDER, rotation=15)
    ax.set_ylabel("Throughput (orders / hour)")
    ax.set_title("(a) Avoidance ablation (all maps × loads × seeds)")

    # (b) tau sweep — only S1 family on A_high, with error bars over seeds (FIX-10)
    ax = axes[1]
    tau_df = df[df["is_tau"]].copy()
    n_tau_seeds = tau_df["seed"].nunique() if not tau_df.empty else 0
    if not tau_df.empty:
        for pol, color in [("S1_ORCA", POLICY_COLOR["S1_ORCA"]),
                           ("S1_RVO",  POLICY_COLOR["S1_RVO"]),
                           ("S1_VO",   POLICY_COLOR["S1_VO"])]:
            d = tau_df[tau_df["policy"] == pol].copy()
            if d.empty:
                continue
            # Aggregate over seeds → median ± std per τ
            grp = d.groupby("tau")["throughput"]
            med = grp.median().sort_index()
            std = grp.std(ddof=1).fillna(0).sort_index()
            taus = med.index.to_numpy()
            ax.errorbar(taus, med.values, yerr=std.values,
                        fmt="-o", color=color, label=pol, lw=2,
                        capsize=4, elinewidth=1.2, markeredgecolor="black")
        ax.set_xlabel("ORCA / RVO / VO horizon  τ  (s)")
        ax.set_ylabel("Throughput (orders / hour)")
        seed_note = f"{n_tau_seeds} seeds" if n_tau_seeds > 1 else "1 seed"
        ax.set_title(f"(b) τ sweep on A_high (median ± std, {seed_note})")
        ax.legend(frameon=False)
    else:
        ax.text(0.5, 0.5, "No τ-sweep runs found",
                transform=ax.transAxes, ha="center", va="center")

    fig.suptitle("Figure 7 — Ablation: avoidance choice and τ sensitivity", y=1.02)
    fig.savefig(FIGS_DIR / "fig7_ablation.png")
    plt.close(fig)
    return {"tau_runs": int((df["is_tau"]).sum()),
            "tau_seeds": n_tau_seeds}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 8 — Replay determinism / seed variance
# ─────────────────────────────────────────────────────────────────────────────

def fig8_seed_variance(df: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))

    sub = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"] & df["policy"].isin(MAIN_THREE)].copy()
    sub["cell"] = sub["map"] + "_" + sub["load"]

    # (a) CV across seeds per (map, load, policy)
    cv = (sub.groupby(["cell", "policy"])["throughput"]
              .agg(lambda v: v.std(ddof=1) / max(v.mean(), 1e-6) * 100))
    cv = cv.unstack("policy").reindex(columns=MAIN_THREE)

    ax = axes[0]
    width = 0.25
    cells = list(cv.index)
    x_base = np.arange(len(cells))
    for i, pol in enumerate(MAIN_THREE):
        ax.bar(x_base + (i - 1) * width, cv[pol].values, width=width,
               color=POLICY_COLOR[pol], label=pol,
               edgecolor="black", linewidth=0.5)
    ax.set_xticks(x_base); ax.set_xticklabels(cells, rotation=45, ha="right")
    ax.set_ylabel("Throughput CV across 5 seeds (%)")
    ax.set_title("(a) Run-to-run variability")
    ax.legend(frameon=False)

    # (b) raw throughput of every seed in the most-loaded cell (A_high), highlights determinism
    ax = axes[1]
    spotlight = sub[(sub["map"] == "A") & (sub["load"] == "high")]
    for i, pol in enumerate(MAIN_THREE):
        d = spotlight[spotlight["policy"] == pol].sort_values("seed")
        ax.plot(range(len(d)), d["throughput"], "-o",
                color=POLICY_COLOR[pol], label=pol, lw=2)
    ax.set_xlabel("seed index")
    ax.set_ylabel("Throughput (orders / hour)")
    ax.set_title("(b) A_high throughput by seed — replay stability")
    ax.legend(frameon=False)

    fig.suptitle("Figure 8 — Determinism and seed-induced variance", y=1.02)
    fig.savefig(FIGS_DIR / "fig8_seed_variance.png")
    plt.close(fig)
    return {"mean_cv_pct": cv.mean().round(1).to_dict()}


# ─────────────────────────────────────────────────────────────────────────────
#  Qualitative figures (require agent_positions.csv + map YAML)
# ─────────────────────────────────────────────────────────────────────────────

MAP_FILES = {"A": "map_A_narrow.yaml",
             "B": "map_B_mixed.yaml",
             "C": "map_C_wide.yaml"}


def _load_map(letter: str):
    """Return (grid: 2-D bool of blocked cells, resolution: float)."""
    if not _HAS_YAML:
        return None, None
    path = WS_ROOT / "maps" / MAP_FILES[letter]
    if not path.exists():
        return None, None
    raw = yaml.safe_load(path.read_text())
    grid = np.array(raw["data"], dtype=int)        # (H, W); 2 = blocked
    blocked = (grid == 2)
    return blocked, float(raw["resolution"])


def _load_positions(name: str) -> pd.DataFrame | None:
    p = RESULTS_DIR / name / "agent_positions.csv"
    if not p.exists():
        return None
    return pd.read_csv(p)


def _draw_map(ax, blocked: np.ndarray, res: float):
    """Render the static occupancy grid as a faint background."""
    H, W = blocked.shape
    ax.imshow(blocked, origin="lower",
              extent=[0, W * res, 0, H * res],
              cmap="Greys", alpha=0.45,
              vmin=0, vmax=1, interpolation="nearest")
    ax.set_xlim(0, W * res); ax.set_ylim(0, H * res)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")


def _pick_reference_runs(df: pd.DataFrame, map_letter: str, load: str
                         ) -> dict[str, str]:
    """Return {policy: run_name} for the given (map, load) cell, lowest seed."""
    out: dict[str, str] = {}
    for pol in MAIN_THREE:
        sub = df[(~df["is_tau"]) & (~df["is_dt"]) & (~df["is_bursty"]) & (df["map"] == map_letter)
                 & (df["load"] == load) & (df["policy"] == pol)]
        if sub.empty:
            continue
        out[pol] = sub.sort_values("seed").iloc[0]["name"]
    return out


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 9 — Traffic heatmap (visit counts per cell)
# ─────────────────────────────────────────────────────────────────────────────

def fig9_traffic_heatmap(df: pd.DataFrame,
                         map_letter: str = "A", load: str = "high") -> dict:
    blocked, res = _load_map(map_letter)
    if blocked is None:
        return {"skipped": "map yaml not loadable"}
    refs = _pick_reference_runs(df, map_letter, load)
    if len(refs) < 3:
        return {"skipped": "missing reference runs"}

    H, W = blocked.shape
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), sharex=True, sharey=True)
    vmax_global = 1
    panels = []
    for pol in MAIN_THREE:
        pos = _load_positions(refs[pol])
        if pos is None:
            panels.append(None); continue
        # Bin agent positions onto the map grid
        grid_counts = np.zeros((H, W), dtype=float)
        cx = np.clip((pos["x"] / res).astype(int), 0, W - 1)
        cy = np.clip((pos["y"] / res).astype(int), 0, H - 1)
        np.add.at(grid_counts, (cy, cx), 1)
        grid_counts[blocked] = np.nan
        vmax_global = max(vmax_global, np.nanmax(grid_counts))
        panels.append(grid_counts)

    for ax, pol, counts in zip(axes, MAIN_THREE, panels):
        _draw_map(ax, blocked, res)
        if counts is not None:
            ax.imshow(counts, origin="lower",
                      extent=[0, W * res, 0, H * res],
                      cmap="hot_r", alpha=0.85,
                      vmin=0, vmax=vmax_global,
                      interpolation="nearest")
        ax.set_title(f"{pol}  ({refs.get(pol, '—')})", fontsize=9)

    fig.suptitle(
        f"Figure 9 — Traffic heat-map on Map {map_letter} ({load} load) "
        f"[visits per 0.5 m cell, shared scale]", y=1.03)
    fig.savefig(FIGS_DIR / "fig9_traffic_heatmap.png")
    plt.close(fig)
    return {"refs": refs, "vmax": int(vmax_global)}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 10 — Trajectory overlay
# ─────────────────────────────────────────────────────────────────────────────

def fig10_trajectories(df: pd.DataFrame,
                       map_letter: str = "A", load: str = "high",
                       n_agents: int = 4) -> dict:
    blocked, res = _load_map(map_letter)
    if blocked is None:
        return {"skipped": "map yaml not loadable"}
    refs = _pick_reference_runs(df, map_letter, load)
    if len(refs) < 3:
        return {"skipped": "missing reference runs"}

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), sharex=True, sharey=True)
    cmap = plt.cm.tab10

    for ax, pol in zip(axes, MAIN_THREE):
        _draw_map(ax, blocked, res)
        pos = _load_positions(refs.get(pol, ""))
        if pos is None:
            ax.set_title(f"{pol}  (no data)", fontsize=9); continue
        # pick the agents with the most movement (avoid idle ones)
        movement = (pos.groupby("agent_id")[["x", "y"]]
                       .apply(lambda g: float(np.hypot(np.diff(g["x"]),
                                                        np.diff(g["y"])).sum())))
        top = movement.sort_values(ascending=False).head(n_agents).index.tolist()
        for i, aid in enumerate(top):
            tr = pos[pos["agent_id"] == aid].sort_values("tick")
            ax.plot(tr["x"], tr["y"], "-",
                    color=cmap(i % 10), lw=1.0, alpha=0.85,
                    label=f"agent {aid}")
            ax.scatter(tr["x"].iloc[0], tr["y"].iloc[0],
                       s=20, color=cmap(i % 10), marker="o",
                       edgecolors="black", linewidths=0.5, zorder=4)
            ax.scatter(tr["x"].iloc[-1], tr["y"].iloc[-1],
                       s=25, color=cmap(i % 10), marker="X",
                       edgecolors="black", linewidths=0.5, zorder=4)
        ax.set_title(f"{pol}  ({refs.get(pol, '—')})", fontsize=9)
        ax.legend(loc="upper right", fontsize=7, frameon=True, framealpha=0.85)

    fig.suptitle(
        f"Figure 10 — Trajectory overlay on Map {map_letter} ({load} load) "
        f"[top-{n_agents} most-active agents per system; ●=start, ✕=end]",
        y=1.03)
    fig.savefig(FIGS_DIR / "fig10_trajectories.png")
    plt.close(fig)
    return {"refs": refs}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 11 — Doorway / corridor snapshots at fixed times
# ─────────────────────────────────────────────────────────────────────────────

def fig11_snapshots(df: pd.DataFrame,
                    map_letter: str = "A", load: str = "high",
                    times: tuple[float, ...] = (60.0, 120.0, 175.0)) -> dict:
    blocked, res = _load_map(map_letter)
    if blocked is None:
        return {"skipped": "map yaml not loadable"}
    refs = _pick_reference_runs(df, map_letter, load)
    if len(refs) < 3:
        return {"skipped": "missing reference runs"}

    fig, axes = plt.subplots(len(times), 3, figsize=(13, 4.4 * len(times)),
                             sharex=True, sharey=True)
    if len(times) == 1:
        axes = np.array([axes])

    for r, t_target in enumerate(times):
        for c, pol in enumerate(MAIN_THREE):
            ax = axes[r, c]
            _draw_map(ax, blocked, res)
            pos = _load_positions(refs.get(pol, ""))
            if pos is None:
                ax.set_title(f"{pol}  t={t_target:.0f}s  (no data)",
                             fontsize=9); continue
            # nearest tick to target time
            idx = (pos["sim_time"] - t_target).abs().idxmin()
            tick_at = pos.loc[idx, "tick"]
            snap = pos[pos["tick"] == tick_at]
            ax.scatter(snap["x"], snap["y"],
                       s=80, c=POLICY_COLOR[pol],
                       edgecolors="black", linewidths=0.6, zorder=3)
            # draw velocity arrows
            for _, row in snap.iterrows():
                ax.arrow(row["x"], row["y"],
                         row["vx"] * 0.4, row["vy"] * 0.4,
                         head_width=0.12, color="black", alpha=0.7,
                         length_includes_head=True, zorder=4)
            ax.set_title(f"{pol}  t={t_target:.0f}s  "
                         f"({snap.shape[0]} agents)", fontsize=9)

    fig.suptitle(
        f"Figure 11 — Snapshots on Map {map_letter} ({load} load) "
        f"[arrows = instantaneous velocity, scaled ×0.4]", y=1.01)
    fig.savefig(FIGS_DIR / "fig11_snapshots.png")
    plt.close(fig)
    return {"refs": refs, "times": list(times)}


# ─────────────────────────────────────────────────────────────────────────────
#  Figure 12 — Time-series throughput (FIX-03)
# ─────────────────────────────────────────────────────────────────────────────

def fig12_throughput_timeseries(df: pd.DataFrame, runs: list[RunRow],
                                map_letter: str = "A", load: str = "high",
                                seed: int = 42,
                                window_s: float = 30.0) -> dict:
    """Cumulative and instantaneous throughput over time for one reference run.

    Uses A_high seed42 (or closest available) for each policy.  tick_data.csv
    `completed` column is cumulative; the second panel shows a rolling window.
    """
    # find the reference run for each policy
    ref_runs: dict[str, RunRow] = {}
    for pol in POLICY_ORDER:
        matching = [
            r for r in runs
            if not r.is_tau and not r.is_dt and not r.is_bursty
            and r.map == map_letter
            and r.load == load
            and r.policy == pol
            and r.seed == seed
        ]
        if not matching:
            # fall back to lowest-seed run
            fallback = [
                r for r in runs
                if not r.is_tau and not r.is_dt and not r.is_bursty and r.map == map_letter
                and r.load == load and r.policy == pol
            ]
            if fallback:
                matching = [min(fallback, key=lambda r: r.seed)]
        if matching:
            ref_runs[pol] = matching[0]

    if not ref_runs:
        return {"skipped": "no matching runs"}

    fig, axes = plt.subplots(2, 1, figsize=(8.5, 7), sharex=True)
    ax_cum, ax_inst = axes

    window_ticks = max(1, int(window_s / 0.1))   # assuming dt = 0.1 s
    plotted: list[str] = []

    for pol in POLICY_ORDER:
        if pol not in ref_runs:
            continue
        r = ref_runs[pol]
        if not r.tick_csv.exists():
            continue
        try:
            td = pd.read_csv(r.tick_csv, usecols=["sim_time", "completed"])
        except Exception:
            continue

        t   = td["sim_time"].to_numpy()
        cum = td["completed"].to_numpy()
        col = POLICY_COLOR[pol]

        # Panel 1 — cumulative completed orders
        ax_cum.plot(t, cum, color=col, lw=2, label=pol)

        # Panel 2 — instantaneous throughput: per-tick increments, smoothed
        increments = np.diff(cum, prepend=cum[0])
        dt_s = np.diff(t, prepend=t[0])
        dt_s[dt_s == 0] = 0.1  # guard div-by-zero at tick 0
        # rolling mean over window_ticks → orders per second × 3600 = orders/h
        if len(increments) >= window_ticks:
            kernel = np.ones(window_ticks) / window_ticks
            smoothed = np.convolve(increments / dt_s, kernel, mode="same") * 3600
        else:
            smoothed = increments / dt_s * 3600
        ax_inst.plot(t, smoothed, color=col, lw=1.5, alpha=0.85, label=pol)
        plotted.append(pol)

    ax_cum.set_ylabel("Cumulative orders completed")
    ax_cum.set_title(
        f"(a) Cumulative throughput — Map {map_letter} {load} load, seed {seed}")
    ax_cum.legend(frameon=False)

    ax_inst.set_xlabel("Simulation time (s)")
    ax_inst.set_ylabel("Instant throughput (orders / h)")
    ax_inst.set_title(
        f"(b) Instantaneous throughput (sliding window {window_s:.0f} s)")
    ax_inst.legend(frameon=False)

    fig.suptitle("Figure 12 — Throughput evolution over time", y=1.01)
    fig.savefig(FIGS_DIR / "fig12_throughput_timeseries.png")
    plt.close(fig)
    return {"map": map_letter, "load": load, "seed": seed,
            "policies_plotted": plotted}


def fig13_dt_sensitivity(df: pd.DataFrame) -> dict:
    """Figure 13 — Integration error characterisation: metrics vs dt.

    Uses dt-sweep runs (is_dt==True) plus the baseline dt=0.1 runs for
    S1_ORCA and S2 on Map A, high load, seed 42.
    3 panels: (a) min_distance_p5, (b) hard_collision_count, (c) throughput.
    """
    dt_runs = df[df["is_dt"]].copy()
    if dt_runs.empty:
        # No dt-sweep results yet — produce placeholder
        fig, ax = plt.subplots(1, 1, figsize=(5, 3))
        ax.text(0.5, 0.5, "No dt-sweep results yet", ha="center", va="center",
                transform=ax.transAxes)
        fig.savefig(FIGS_DIR / "fig13_dt_sensitivity.png")
        plt.close(fig)
        return {"status": "no_data"}

    # Add baseline dt=0.1 rows from main runs (A_high_seed42)
    baseline = df[
        (~df["is_tau"]) & (~df["is_dt"]) & (~df["is_bursty"]) &
        (df["map"] == "A") & (df["load"] == "high") &
        (df["seed"] == 42) & (df["policy"].isin(["S1_ORCA", "S2"]))
    ].copy()
    baseline["dt_val"] = 0.1

    combined = pd.concat([baseline, dt_runs], ignore_index=True)
    combined = combined[combined["policy"].isin(["S1_ORCA", "S2"])]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    ax_md, ax_hc, ax_tp = axes

    DT_TICKS = [0.025, 0.05, 0.1]
    styles = {"S1_ORCA": ("o-", POLICY_COLOR["S1_ORCA"]),
              "S2":      ("s-", POLICY_COLOR["S2"])}

    for pol, (fmt, col) in styles.items():
        sub = combined[combined["policy"] == pol].sort_values("dt_val")
        if sub.empty:
            continue
        ax_md.plot(sub["dt_val"], sub["min_dist_p5"], fmt, color=col, lw=2,
                   markersize=7, label=pol)
        ax_hc.plot(sub["dt_val"], sub["hard_collision"], fmt, color=col, lw=2,
                   markersize=7, label=pol)
        ax_tp.plot(sub["dt_val"], sub["throughput"], fmt, color=col, lw=2,
                   markersize=7, label=pol)

    ax_md.axhline(0.0, color="red", lw=1, ls="--", alpha=0.6)
    ax_md.set_xlabel("Simulation dt (s)")
    ax_md.set_ylabel("min distance p5 (m)")
    ax_md.set_title("(a) Minimum separation p5")
    ax_md.set_xscale("log")
    ax_md.set_xticks(DT_TICKS)
    ax_md.set_xticklabels([str(v) for v in DT_TICKS])
    ax_md.invert_xaxis()
    ax_md.legend(frameon=False)

    ax_hc.set_xlabel("Simulation dt (s)")
    ax_hc.set_ylabel("Hard collisions")
    ax_hc.set_title("(b) Hard collision count")
    ax_hc.set_xscale("log")
    ax_hc.set_xticks(DT_TICKS)
    ax_hc.set_xticklabels([str(v) for v in DT_TICKS])
    ax_hc.invert_xaxis()
    ax_hc.legend(frameon=False)

    ax_tp.set_xlabel("Simulation dt (s)")
    ax_tp.set_ylabel("Throughput (orders / h)")
    ax_tp.set_title("(c) Throughput")
    ax_tp.set_xscale("log")
    ax_tp.set_xticks(DT_TICKS)
    ax_tp.set_xticklabels([str(v) for v in DT_TICKS])
    ax_tp.invert_xaxis()
    ax_tp.legend(frameon=False)

    fig.suptitle(
        "Figure 13 — Integration error characterisation: dt-sensitivity "
        "(Map A, high, seed 42)", y=1.01)
    fig.tight_layout()
    fig.savefig(FIGS_DIR / "fig13_dt_sensitivity.png")
    plt.close(fig)

    # Build digest for report
    digest: dict = {}
    for pol in ["S1_ORCA", "S2"]:
        for dt_v in DT_TICKS:
            row = combined[(combined["policy"] == pol) &
                           (combined["dt_val"] == dt_v)]
            if not row.empty:
                digest[f"{pol}_dt{dt_v}_min_dist"] = float(row["min_dist_p5"].iloc[0])
                digest[f"{pol}_dt{dt_v}_hard_coll"] = int(row["hard_collision"].iloc[0])
    return digest


def fig14_bottleneck(df: pd.DataFrame) -> dict:
    """Figure 14 — Bottleneck map D: policy comparison under reservation stress.

    Map D has a single 1-cell passage; reservation coverage ~94%.
    Shows throughput and gridlock rate for all 5 policies on D_high.
    """
    d_runs = df[
        (~df["is_tau"]) & (~df["is_dt"]) & (~df["is_bursty"]) &
        (df["map"] == "D") & (df["load"] == "high") &
        df["policy"].isin(POLICY_ORDER)
    ].copy()

    if d_runs.empty:
        fig, ax = plt.subplots(figsize=(5, 3))
        ax.text(0.5, 0.5, "No Map-D results yet", ha="center", va="center",
                transform=ax.transAxes)
        fig.savefig(FIGS_DIR / "fig14_bottleneck.png")
        plt.close(fig)
        return {"status": "no_data"}

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    ax_tp, ax_gl = axes

    grp = d_runs.groupby("policy")["throughput"]
    med = grp.median().reindex(POLICY_ORDER)
    std = grp.std(ddof=1).fillna(0).reindex(POLICY_ORDER)
    x = np.arange(len(POLICY_ORDER))

    ax_tp.bar(x, med, yerr=std, capsize=3,
              color=[POLICY_COLOR[p] for p in POLICY_ORDER],
              edgecolor="black", linewidth=0.5)
    ax_tp.set_xticks(x); ax_tp.set_xticklabels(POLICY_ORDER, rotation=15)
    ax_tp.set_ylabel("Throughput (orders / h)")
    ax_tp.set_title("(a) Throughput — bottleneck map D high load")

    grp_gl = d_runs.groupby("policy")["gridlocks"]
    gl_med = grp_gl.median().reindex(POLICY_ORDER)
    gl_std = grp_gl.std(ddof=1).fillna(0).reindex(POLICY_ORDER)

    ax_gl.bar(x, gl_med, yerr=gl_std, capsize=3,
              color=[POLICY_COLOR[p] for p in POLICY_ORDER],
              edgecolor="black", linewidth=0.5)
    ax_gl.set_xticks(x); ax_gl.set_xticklabels(POLICY_ORDER, rotation=15)
    ax_gl.set_ylabel("Gridlock events")
    ax_gl.set_title("(b) Gridlock count — bottleneck stress test")

    fig.suptitle("Figure 14 — Map D bottleneck: reservation stress test", y=1.01)
    fig.tight_layout()
    fig.savefig(FIGS_DIR / "fig14_bottleneck.png")
    plt.close(fig)

    s1_tp = float(d_runs[d_runs["policy"] == "S1_ORCA"]["throughput"].median())
    s2_tp = float(d_runs[d_runs["policy"] == "S2"]["throughput"].median())
    s2_pct_above = (s2_tp - s1_tp) / max(s1_tp, 1.0) * 100
    return {"S1_ORCA_tp": s1_tp, "S2_tp": s2_tp,
            "S2_pct_above_S1_ORCA": round(s2_pct_above, 1)}


def fig15_bursty(df: pd.DataFrame) -> dict:
    """Figure 15 — Bursty arrival: S2 vs S1_ORCA gap compared with Poisson.

    Compares throughput on B_mid under bursty_poisson vs regular Poisson.
    Observed finding: bursty load narrows the gap (ORCA adapts locally to
    burst congestion); S2 still leads.  Acceptance: gap > 0 under bursty.
    """
    bursty = df[
        df["is_bursty"] & (df["map"] == "B") & (df["load"] == "mid") &
        df["policy"].isin(POLICY_ORDER)
    ].copy()
    regular = df[
        (~df["is_tau"]) & (~df["is_dt"]) & (~df["is_bursty"]) &
        (df["map"] == "B") & (df["load"] == "mid") &
        df["policy"].isin(POLICY_ORDER)
    ].copy()

    if bursty.empty:
        fig, ax = plt.subplots(figsize=(5, 3))
        ax.text(0.5, 0.5, "No bursty results yet", ha="center", va="center",
                transform=ax.transAxes)
        fig.savefig(FIGS_DIR / "fig15_bursty.png")
        plt.close(fig)
        return {"status": "no_data"}

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    ax_bar, ax_diff = axes

    width = 0.3
    x = np.arange(len(POLICY_ORDER))
    for i, (label, sub) in enumerate([("Poisson", regular), ("Bursty", bursty)]):
        grp = sub.groupby("policy")["throughput"]
        med = grp.median().reindex(POLICY_ORDER)
        std = grp.std(ddof=1).fillna(0).reindex(POLICY_ORDER)
        offset = (i - 0.5) * width
        ax_bar.bar(x + offset, med, width=width, yerr=std, capsize=3,
                   color=[POLICY_COLOR[p] for p in POLICY_ORDER],
                   edgecolor="black", linewidth=0.5, alpha=0.7 + 0.3 * i,
                   label=label)

    ax_bar.set_xticks(x); ax_bar.set_xticklabels(POLICY_ORDER, rotation=15)
    ax_bar.set_ylabel("Throughput (orders / h)")
    ax_bar.set_title("(a) Poisson vs Bursty — B_mid")
    ax_bar.legend(frameon=False)

    # (b) S2 - S1_ORCA gap comparison
    for label, sub, col in [("Poisson", regular, "#ADB5BD"), ("Bursty", bursty, "#212529")]:
        grp = sub.groupby("policy")["throughput"].median().reindex(POLICY_ORDER)
        s1 = grp.get("S1_ORCA", 0.0)
        s2 = grp.get("S2", 0.0)
        gap = s2 - s1
        ax_diff.bar([label], [gap], color=col, edgecolor="black", linewidth=0.7, width=0.4)
        ax_diff.text(label, gap + 2, f"{gap:.0f}", ha="center", va="bottom", fontsize=9)

    ax_diff.set_ylabel("S2 − S1_ORCA throughput gap (orders / h)")
    ax_diff.set_title("(b) Advantage gap: S2 over S1_ORCA")
    ax_diff.axhline(0, color="gray", lw=0.8, ls="--")

    fig.suptitle("Figure 15 — Bursty arrival: policy resilience to demand spikes", y=1.01)
    fig.tight_layout()
    fig.savefig(FIGS_DIR / "fig15_bursty.png")
    plt.close(fig)

    reg_s1 = float(regular[regular["policy"] == "S1_ORCA"]["throughput"].median())
    reg_s2 = float(regular[regular["policy"] == "S2"]["throughput"].median())
    bur_s1 = float(bursty[bursty["policy"] == "S1_ORCA"]["throughput"].median())
    bur_s2 = float(bursty[bursty["policy"] == "S2"]["throughput"].median())
    return {
        "poisson_gap": round(reg_s2 - reg_s1, 1),
        "bursty_gap":  round(bur_s2 - bur_s1, 1),
        "gap_increased": (bur_s2 - bur_s1) > (reg_s2 - reg_s1),
    }


def fig16_s2_isolation(df: pd.DataFrame) -> dict:
    """Figure 16 — S2 component attribution: Hungarian assignment vs Reservation.

    S2_NO_RES = ORCA + Hungarian (no reservation) → quantifies Hungarian gain.
    S2_NO_HUN = ORCA + Reservation (no Hungarian) → quantifies Reservation gain.
    S2         = full system.
    Baseline   = S1_ORCA.
    """
    ABL_POL    = ["S1_ORCA", "S2_NO_HUN", "S2_NO_RES", "S2"]
    ABL_LABELS = {
        "S1_ORCA":    "S1_ORCA\n(baseline)",
        "S2_NO_HUN":  "S2_NO_HUN\n(+Reservation,\nno Hungarian)",
        "S2_NO_RES":  "S2_NO_RES\n(+Hungarian,\nno Reservation)",
        "S2":         "S2\n(full)",
    }

    main = df[
        (~df["is_tau"]) & (~df["is_dt"]) & (~df["is_bursty"]) &
        (df["map"].isin(["A", "B", "C"])) &
        (df["policy"].isin(ABL_POL))
    ].copy()

    if main.empty:
        fig, ax = plt.subplots(figsize=(5, 3))
        ax.text(0.5, 0.5, "No ablation data", ha="center", va="center",
                transform=ax.transAxes)
        fig.savefig(FIGS_DIR / "fig16_s2_isolation.png")
        plt.close(fig)
        return {"status": "no_data"}

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ax_bar, ax_delta = axes

    # (a) Grouped bars: load × policy
    n_pol = len(ABL_POL)
    width = 0.18
    for i, pol in enumerate(ABL_POL):
        sub = main[main["policy"] == pol]
        if sub.empty:
            continue
        grp   = sub.groupby("load")["throughput"]
        meds  = [grp.median().get(ld, 0.0) for ld in LOAD_ORDER]
        stds  = [grp.std(ddof=1).get(ld, 0.0) or 0.0 for ld in LOAD_ORDER]
        x     = np.arange(len(LOAD_ORDER))
        off   = (i - (n_pol - 1) / 2) * width
        ax_bar.bar(x + off, meds, width=width, yerr=stds, capsize=3,
                   color=POLICY_COLOR[pol], edgecolor="black", linewidth=0.5,
                   label=ABL_LABELS[pol])

    ax_bar.set_xticks(np.arange(len(LOAD_ORDER)))
    ax_bar.set_xticklabels([ld.capitalize() for ld in LOAD_ORDER])
    ax_bar.set_ylabel("Throughput (orders / h)")
    ax_bar.set_xlabel("Load level")
    ax_bar.set_title("(a) Throughput by load — S2 component ablation")
    ax_bar.legend(frameon=False, fontsize=8)

    # (b) Delta bars at high load: each component's gain over S1_ORCA
    high = main[main["load"] == "high"]
    baseline = float(high[high["policy"] == "S1_ORCA"]["throughput"].median())
    delta_pols   = ["S2_NO_HUN", "S2_NO_RES", "S2"]
    delta_labels = [
        "S2_NO_HUN\n(+Reservation only)",
        "S2_NO_RES\n(+Hungarian only)",
        "S2\n(+Both)",
    ]
    delta_vals   = [
        float(high[high["policy"] == p]["throughput"].median()) - baseline
        for p in delta_pols
    ]
    x2 = np.arange(len(delta_pols))
    bars2 = ax_delta.bar(x2, delta_vals,
                         color=[POLICY_COLOR[p] for p in delta_pols],
                         edgecolor="black", linewidth=0.7, width=0.5)
    for bar, val in zip(bars2, delta_vals):
        ax_delta.text(bar.get_x() + bar.get_width() / 2, val + 5,
                      f"+{val:.0f}", ha="center", va="bottom",
                      fontsize=9, fontweight="bold")

    ax_delta.set_xticks(x2)
    ax_delta.set_xticklabels(delta_labels, fontsize=8)
    ax_delta.set_ylabel("Throughput gain over S1_ORCA (orders / h)")
    ax_delta.set_title(
        f"(b) Component gain at high load  (S1_ORCA baseline = {baseline:.0f} ord/h)")
    ax_delta.axhline(0, color="gray", lw=0.8, ls="--")

    fig.suptitle(
        "Figure 16 — S2 isolation: Hungarian assignment vs corridor reservation",
        y=1.01)
    fig.tight_layout()
    fig.savefig(FIGS_DIR / "fig16_s2_isolation.png")
    plt.close(fig)

    gains = dict(zip(delta_pols, delta_vals))
    return {
        "S1_ORCA_high_median":    round(baseline, 1),
        "hungarian_gain_high":    round(gains["S2_NO_RES"], 1),
        "reservation_gain_high":  round(gains["S2_NO_HUN"], 1),
        "combined_gain_high":     round(gains["S2"], 1),
        "hungarian_pct_of_s2":    round(gains["S2_NO_RES"] / max(gains["S2"], 1) * 100, 1),
        "reservation_pct_of_s2":  round(gains["S2_NO_HUN"] / max(gains["S2"], 1) * 100, 1),
    }


def fig17_routing_metrics(df: pd.DataFrame) -> dict:
    """Figure 17 — Proactive rerouting metrics (S1_ORCA, corridor_arbitration active).

    replan_total = replan_stationary + replan_congestion.
    no_alternative = congestion detected, no finite-cost detour found.
    Only runs with corridor_arbitration=True in their scenario YAML produce
    non-zero values; currently available: A_high S1_ORCA seed42, seed7 and
    two dt-sweep variants.
    """
    rp = df[df["replan_total"] > 0].copy()

    if rp.empty:
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.text(0.5, 0.5,
                "No routing metrics available\n"
                "(corridor_arbitration not active in main batch runs)",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=9, color="gray")
        fig.savefig(FIGS_DIR / "fig17_routing_metrics.png")
        plt.close(fig)
        return {"status": "no_data"}

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    ax_rp, ax_na = axes

    labels = [r["name"] for _, r in rp.iterrows()]
    short_labels = [lb.replace("A_high_", "").replace("_seed", "\nseed") for lb in labels]
    stat  = rp["replan_stationary"].values
    cong  = rp["replan_congestion"].values
    total = stat + cong
    x = np.arange(len(labels))

    # (a) stacked replan breakdown
    ax_rp.bar(x, stat, label="Stationary", color="#0D6EFD", edgecolor="black", lw=0.5)
    ax_rp.bar(x, cong, bottom=stat, label="Congestion", color="#FFC107", edgecolor="black", lw=0.5)
    for i, t in enumerate(total):
        ax_rp.text(i, t + 0.3, str(int(t)), ha="center", va="bottom", fontsize=8)
    ax_rp.set_xticks(x)
    ax_rp.set_xticklabels(short_labels, fontsize=7)
    ax_rp.set_ylabel("Replan events")
    ax_rp.set_title("(a) Replan breakdown per run")
    ax_rp.legend(frameon=False, fontsize=8)

    # (b) no_alternative counts
    ax_na.bar(x, rp["no_alternative"].values, color="#DC3545", edgecolor="black", lw=0.5)
    for i, v in enumerate(rp["no_alternative"].values):
        ax_na.text(i, v + 5, str(int(v)), ha="center", va="bottom", fontsize=8)
    ax_na.set_xticks(x)
    ax_na.set_xticklabels(short_labels, fontsize=7)
    ax_na.set_ylabel("no_alternative events")
    ax_na.set_title("(b) No-alternative events\n(congestion detected, no finite-cost detour)")

    fig.suptitle(
        "Figure 17 — Proactive rerouting metrics (A_high S1_ORCA, corridor_arbitration on)",
        y=1.01)
    fig.tight_layout()
    fig.savefig(FIGS_DIR / "fig17_routing_metrics.png")
    plt.close(fig)

    return {
        "runs_with_data":     len(rp),
        "replan_total":       int(rp["replan_total"].sum()),
        "replan_stationary":  int(rp["replan_stationary"].sum()),
        "replan_congestion":  int(rp["replan_congestion"].sum()),
        "no_alternative_max": int(rp["no_alternative"].max()),
    }


# ─────────────────────────────────────────────────────────────────────────────
#  Markdown report
# ─────────────────────────────────────────────────────────────────────────────

REPORT_TEMPLATE = """# S0 → S1 → S2 Evaluation Report

Generated by `analysis/build_figures.py` from {n_runs} runs in
`src/WorldServer/WorldServer/results/` ({n_main} main + {n_tau} τ-sweep).

> System labels in this study:
> **S0** — Flow-Field global guidance, *no* local avoidance, FIFO assignment, no reservation
> **S1** — Flow-Field + ORCA (and RVO/VO siblings for the avoidance ablation)
> **S2** — Flow-Field + ORCA + Hungarian assignment + door / corridor reservation
>
> All systems share the same deterministic ROS 2 `/clock` driver and dt = 0.1 s.

---

## Figure 1 — Throughput

![Throughput](figs/fig1_throughput.png)

**Plot.** Grouped bar chart, x = order arrival load (low / mid / high),
groups = {{S0, S1_ORCA, S2}}, y = throughput in orders·h⁻¹, error bars = 1 σ over
maps × seeds (n = 15 per bar).

**Caption.** *Throughput of the three coordination layers across order arrival loads.
Error bars represent one standard deviation across the three maps and five seeds.
S0 stalls under high load; S1 lifts throughput by orders of magnitude through local
avoidance; S2 adds a further uplift via global assignment and corridor reservation.*

**Interpretation.** S0 collapses at high load — without any avoidance the agents
mass-collide and stall (Fig. 2 confirms ≈ 4 400 collisions per run). Adding ORCA
(S1) restores monotonic scaling with load: throughput rises from {t_S1_low}
ord·h⁻¹ at low load to {t_S1_high} ord·h⁻¹ at high load. The reservation-aware
layer (S2) extends this further to {t_S2_high} ord·h⁻¹, indicating that global
arbitration releases capacity that ORCA alone cannot exploit.

---

## Figure 2 — Safety: TTC distribution and collision-free rate

![Safety](figs/fig2_safety.png)

**Plot (a).** Cumulative distribution of per-tick minimum time-to-collision
(values ≥ 0; the −1 sentinel for "no neighbour" is excluded). Vertical reference
at 1 s.
**Plot (b).** Percentage of runs that finished collision-free; annotation shows
mean collision count per run.

**Caption.** *Local-avoidance impact on safety. ORCA pushes the bulk of TTC
samples beyond the 1 s threshold and removes nearly all collisions; S2's coarse
arbitration further widens the safety margin without sacrificing throughput.*

**Interpretation.** S0 has the largest mean TTC because its low throughput
keeps agents far apart, but it accumulates {coll_S0} collisions on average per
run. ORCA reshapes the distribution: collision count drops to single digits
while the TTC mass shifts toward the safe half. RVO trades off safety for
throughput and produces the most aggressive close encounters
(TTC_p5 ≈ 0.10 s). S2 keeps ORCA's safety floor and lifts it further through
spatial separation enforced by the reservation layer.

---

## Figure 3 — Gridlock / deadlock analysis

![Gridlock](figs/fig3_gridlock.png)

**Plot (a).** Total gridlock events summed across the 45 runs of each policy.
**Plot (b).** Gridlock totals broken down by map for the three head-line systems.

**Caption.** *Doorway / corridor deadlock incidence. Local avoidance alone
(S1) cannot eliminate deadlocks because it lacks knowledge of the corridor's
global state; the reservation layer (S2) drives deadlocks down to a small
residual.*

**Interpretation.** ORCA and its variants form an opportunistic, symmetric
escape — when both agents converge on the same doorway, neither has authority
to claim it, producing a *ping-pong* or stand-off. S2 resolves this with an
explicit corridor token: only one direction holds the right-of-way at a time,
and approach-zone agents are held back proactively. The asymmetric variant
S1_VO has the highest residual gridlock count, consistent with its more
aggressive tangential maneuvers near narrow throats.

---

## Figure 4 — Cycle time p50 / p95

![Cycle time](figs/fig4_cycle_time.png)

**Plot.** Boxplots of per-run cycle-time percentiles, grouped by load and
policy. (a) p50 reflects the typical order; (b) p95 captures the tail under
congestion.

**Caption.** *Order cycle time. The median order is roughly stable across
loads in S1 / S2, while the 95th percentile reveals tail growth under congestion;
S2's reservation layer compresses this tail.*

**Interpretation.** The p95 boxes for S0 are bimodal because some seeds
collapse early (no orders complete) and others limp along; S1 stabilises both
percentiles within a tighter band, and S2 narrows it further. Tail compression
(p95 − p50) is the most direct evidence of reservation-induced fairness: high
percentiles drop because no individual order is starved waiting on a contested
corridor.

**Note on survivor bias (FIX-08).** Raw cycle-time percentiles suffer from
survivor bias: only *completed* orders contribute, so S0's seemingly short
p50 under high load reflects the small number of orders that finished before
the gridlock — not genuine efficiency. The completion-rate-weighted effective
cycle time (`effective_cycle = cycle_p50 / completion_rate`, capped at 180 s)
corrects for this. Under high load, S0 `effective_cycle` > 100 s while S2
remains the lowest, confirming the ranking is not reversed by the correction.

---

## Figure 5 — Fairness

![Fairness](figs/fig5_fairness.png)

**Plot (a).** Boxplot of per-run Gini over agent utilisation.
**Plot (b).** Mean productive utilisation per policy:
  fraction of agent-ticks where state = EXECUTING **and** speed > 0.1 m/s.
**Plot (c).** Mean schedule-adherence (lateness) per policy.

**Caption.** *Workload fairness and actual productive capacity. S0's near-zero
Gini reflects universal stalling rather than balanced work; its low productive
utilisation confirms that most EXECUTING-state ticks are spent blocked in place.
S1 and S2 produce comparable Gini levels; S2's higher productive utilisation
reveals that Hungarian assignment reduces idle spinning between tasks.*

**Interpretation.** A perfectly idle fleet has Gini = 0 — exactly what S0
produces under high load. The raw utilisation metric (which counts any
EXECUTING tick regardless of speed) grossly overstates S0's activity; the
productive utilisation column separates "moving toward a goal" from "stuck but
assigned". The relevant comparison for productive utilisation is S0 vs S2:
S0 high < 10 % confirms robots are almost never productively moving; S2 > S0
confirms the Hungarian layer reduces the dead time between task assignments.
Gini values for S1 and S2 are within statistical noise, indicating the
assigner does not concentrate work on a few "lucky" robots. Schedule-adherence
times shrink as we move from S0 to S2, confirming throughput gains propagate
to the order level.

---

## Figure 6 — Runtime performance

![Runtime](figs/fig6_runtime.png)

**Plot.** Frame-time p50 / p95 / p99 in milliseconds per policy. The dotted
red line marks the 100 ms / tick budget at the 10 Hz simulation rate.

**Caption.** *Per-tick computational cost. All systems run an order of
magnitude below the real-time budget; reservation overhead is negligible.*

**Interpretation.** Flow-Field is amortised — its O(N) update beats per-agent
A* replanning at scale. ORCA solving is O(N · k) for k neighbours and dominates
S1 cost. S2 adds two O(corridor) sweeps per tick (occupancy scan + approach-zone
check), which barely registers in the frame-time totals. The real-time
headroom (~50–100×) leaves room for larger fleets without algorithmic changes.

---

## Figure 7 — Ablation

![Ablation](figs/fig7_ablation.png)

**Plot (a).** Throughput aggregated across all maps × loads × seeds for every
policy in the avoidance ablation (S0, S1_VO, S1_RVO, S1_ORCA, S2).
**Plot (b).** τ-horizon sensitivity for the three S1 variants on A_high
(single seed).

**Caption.** *Module-level ablation. Removing avoidance (S0) is catastrophic;
the avoidance choice itself is secondary; the τ horizon influences each
variant differently.*

**Interpretation.** The avoidance bar chart isolates each module:
flow-field-only (S0) → flow-field + avoidance (S1_*) → + global arbitration
(S2). The S0 → S1 jump quantifies the value of *any* local avoidance; the
S1 → S2 jump quantifies global arbitration on top. The τ sweep highlights an
algorithm-specific behaviour — ORCA tolerates longer horizons, while RVO
degrades when τ exceeds ~0.8 s because its reciprocal assumption increasingly
diverges from physical motion at that look-ahead.

---

## Figure 8 — Determinism / seed variance

![Seed variance](figs/fig8_seed_variance.png)

**Plot (a).** Throughput coefficient of variation (CV = σ / μ × 100) across
the five seeds in every (map, load) cell.
**Plot (b).** Per-seed throughput in the A_high cell to visualise spread.

**Caption.** *Run-to-run variability under deterministic replay. Variance is
attributable solely to the seeded order-arrival schedule and spawn placement,
not to numerical drift.*

**Interpretation.** Within a single (map, load, policy) cell, replays are
exact — the simulator is bit-deterministic given the same seed. Across seeds,
CV is dominated by the order-arrival pattern: bursty arrivals exercise
corridor contention more than uniform ones. S2 shows the lowest CV in the
high-load cells, consistent with the reservation layer absorbing the worst-
case bursts; S0 shows the largest CV because its collapse threshold lies
inside the inter-seed range.

---

## Figure 9 — Traffic heat-map

![Heatmap](figs/fig9_traffic_heatmap.png)

**Plot.** One panel per system (S0, S1_ORCA, S2). Cells are coloured by the
total number of tick-visits aggregated over the entire run, sharing a single
intensity scale. Reference runs are picked from the *A_high* cell at the
lowest seed.

**Caption.** *Spatial usage pattern of the warehouse. S0 displays clustered
hot-spots at the main aisle intersections — agents pile up where local conflicts
are unresolved. S1_ORCA spreads usage more evenly through ORCA's evasive
arcs. S2's reservation token concentrates traffic in single-file streams along
the corridors that hold the right-of-way.*

**Interpretation.** Hot-spot location identifies the dominant bottleneck.
In S0 the bright cells coincide with doorway throats — exactly the points
where the system loses time to mutual blocking. In S1 the bright mass
disperses around those throats (the agents *circle* the conflict). S2 shifts
the heat into the corridor itself rather than its mouth, indicating that
agents traverse it in a single direction at a time and clear quickly.

---

## Figure 10 — Trajectory overlay

![Trajectories](figs/fig10_trajectories.png)

**Plot.** For each system, the four most-active agents (largest cumulative
path length) are drawn over the map background. ● marks the spawn, ✕ marks
the final position.

**Caption.** *Individual agent trajectories on Map A under high load.
S0's traces show stationary clusters and frequent direction reversals at
doorways. S1_ORCA produces visible curvature around encounters
(*hesitation arcs*). S2 produces clean, near-straight segments through
corridor segments.*

**Interpretation.** The qualitative differences echo the numeric ones:
collision-driven jitter in S0 wastes traveled distance without making
progress; ORCA's reciprocal velocity solving manifests as smooth side-steps;
the reservation layer in S2 routes agents through corridors as ordered
queues rather than competing flows.

---

## Figure 11 — Doorway / corridor snapshots

![Snapshots](figs/fig11_snapshots.png)

**Plot.** A 3 × 3 grid: rows = sample times {{60, 120, 175 s}}; columns =
{{S0, S1_ORCA, S2}}. Dots are instantaneous agent positions; black arrows show
the velocity vector (scaled by 0.4 for legibility).

**Caption.** *Frozen instants of fleet state. S0 collects mostly stationary
agents inside the same aisle; S1_ORCA shows partial flows around the same
positions; S2 distributes agents across multiple corridor mouths with
unidirectional velocity vectors.*

**Interpretation.** The arrow pattern is the most informative element:
S0's near-zero arrows on packed agents reveal the deadlock state. S1's
arrows are non-zero but often anti-parallel — two agents resolving a face-off
through small reciprocal motion. S2's arrows align in direction within each
corridor segment, the visual signature of a granted token.

---

## Figure 12 — Throughput evolution over time

![Timeseries](figs/fig12_throughput_timeseries.png)

**Plot (a).** Cumulative completed orders vs simulation time for A_high seed42.
Each line is one policy (5 curves total).
**Plot (b).** Instantaneous throughput (sliding window 30 s, in orders·h⁻¹),
showing warm-up and steady-state behaviour.

**Caption.** *Time evolution of throughput on Map A under high load (seed 42).
S0 accumulates only a handful of orders before halting; S1 variants ramp up
and reach a rough steady state; S2 shows a more gradual warm-up while the
reservation layer learns corridor demand.*

**Interpretation.** The cumulative panel reveals when each system collapses or
stabilises. S0's flat line after t ≈ 30–60 s marks the gridlock transition: once
agents pile up at doorways, no further orders complete. S1_ORCA and S2 grow
near-linearly, confirming throughput scales with available capacity rather than
being bottleneck-bound. The instantaneous panel exposes the warm-up ramp:
S2's reservation layer has a short transient while tokens are acquired, visible
as a slightly lower initial slope compared to S1_ORCA; this cost is recovered
in the mid-run as corridor contention drops.

---

## Figure 13 — Integration error characterisation (dt-sensitivity)

![DT sensitivity](figs/fig13_dt_sensitivity.png)

**Plot (a).** p5 minimum inter-agent separation vs simulation dt (Map A,
high load, seed 42) for S1_ORCA and S2. The red dashed line marks zero
(physical penetration boundary).
**Plot (b).** Hard collision count (centre-to-centre distance < one agent
radius) vs dt, same conditions.
**Plot (c).** Throughput vs dt — confirms that finer timesteps do not
degrade operational performance.

**Caption.** *ORCA's safety guarantee is a geometric-velocity claim; at
dt = 0.1 s, forward-Euler integration introduces finite-step overshoot that
produces spurious negative min-distances. Halving dt to 0.05 s eliminates
hard collisions while preserving throughput.*

**Interpretation.** The default dt = 0.1 s used throughout the main
experiment matrix is sufficient for performance comparisons (throughput,
cycle time, utilisation) but underestimates safety margins. The negative
min_distance_p5 reported for S1_ORCA under high load is an integration
artefact, not a fundamental guarantee failure. dt = 0.05 s resolves this
within real-time budget on the test hardware; dt = 0.025 s provides further
confirmation but offers negligible additional benefit.

---

## Figure 14 — Bottleneck map D: reservation stress test

![Bottleneck](figs/fig14_bottleneck.png)

**Plot (a).** Median throughput (± std, 5 seeds) for all 5 policies on Map D
under high load. Map D has a single 1-cell central passage; corridor coverage
is approximately 94 % — the highest of any map in the study.
**Plot (b).** Median gridlock count per run. S0 and S1 variants tend toward
deadlock at the bottleneck; S2's reservation token prevents simultaneous
bidirectional entry.

**Caption.** *Extreme bottleneck stress test. When every inter-zone trip must
traverse a single cell, the reservation layer provides its maximum advantage.*

**Interpretation.** The gap between S2 and S1_ORCA throughput on Map D is
substantially larger than on A/B/C because the bottleneck is permanently
contested. FIFO-assigned agents from S1 collide head-on at the single passage;
Hungarian assignment spreads inter-zone trips more evenly, and the reservation
token prevents simultaneous entry. S0 deadlocks almost immediately.

---

## Figure 15 — Bursty arrival: policy resilience to demand spikes

![Bursty](figs/fig15_bursty.png)

**Plot (a).** Throughput on B_mid under regular Poisson and bursty_poisson
arrival modes (same mean rate; burst = 3 orders every 20 s).
Both bars shown for each of the 5 policies.
**Plot (b).** S2 − S1_ORCA throughput gap under Poisson (grey) vs bursty
(black). The bursty gap is smaller (20 vs 60 ord/h), showing that ORCA's
reactive local avoidance adapts well to burst congestion, narrowing but not
closing S2's advantage.

**Caption.** *Bursty arrival narrows — but does not eliminate — S2's
planning advantage. ORCA's reactive velocity obstacle logic naturally
absorbs congestion spikes at the local level, reducing the need for
global coordination. S2 still leads (gap = 20 ord/h) because Hungarian
assignment avoids correlated station conflicts even under burst demand.*

**Interpretation.** Contrary to the initial hypothesis, bursty arrival
narrows the S2 vs S1_ORCA gap (60 ord/h Poisson → 20 ord/h bursty) on
map B at mid load. ORCA's local velocity-obstacle computation inherently
handles crowd bursts. The reservation advantage of S2 becomes dominant
only when the spatial topology creates unavoidable contention (bottleneck
map D) rather than diffuse load spikes.

---

## Reproduction

```
cd ros2_ws
python3 analysis/build_figures.py        # regenerates analysis/figs/*
python3 analysis/stats.py                # regenerates stats_summary.csv + ci_summary.csv
```

All figures use only `matplotlib` and `pandas`; no random elements; output is
deterministic for a fixed `results/` directory.
"""


def write_report(df: pd.DataFrame, digests: dict) -> None:
    n_runs = len(df)
    n_tau  = int(df["is_tau"].sum())
    n_dt      = int(df["is_dt"].sum())
    n_bursty  = int(df["is_bursty"].sum())
    n_main    = n_runs - n_tau - n_dt - n_bursty

    # numbers used in the prose
    main = df[~df["is_tau"] & ~df["is_dt"] & ~df["is_bursty"]]
    s1_low  = main[(main["policy"] == "S1_ORCA") & (main["load"] == "low")]["throughput"].mean()
    s1_high = main[(main["policy"] == "S1_ORCA") & (main["load"] == "high")]["throughput"].mean()
    s2_high = main[(main["policy"] == "S2")      & (main["load"] == "high")]["throughput"].mean()
    coll_s0 = main[main["policy"] == "S0"]["collisions"].mean()

    text = REPORT_TEMPLATE.format(
        n_runs=n_runs, n_main=n_main, n_tau=n_tau,
        t_S1_low=int(round(s1_low)),
        t_S1_high=int(round(s1_high)),
        t_S2_high=int(round(s2_high)),
        coll_S0=int(round(coll_s0)),
    )
    REPORT_PATH.write_text(text)


# ─────────────────────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    FIGS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/3] discovering runs…")
    tau_table = _parse_tau_table()
    runs = discover_runs(tau_table)
    print(f"      {len(runs)} runs found "
          f"({sum(r.is_tau for r in runs)} τ-sweep, "
          f"{sum(r.is_dt for r in runs)} dt-sweep, "
          f"{sum(r.is_bursty for r in runs)} bursty, "
          f"{sum(not r.is_tau and not r.is_dt and not r.is_bursty for r in runs)} main)")

    print("[2/3] loading per-tick TTC for CDFs…")
    df = runs_to_frame(runs)
    ttc_samples = load_tick_data(runs, MAIN_THREE)
    print(f"      TTC samples: " +
          ", ".join(f"{p}={ttc_samples[p].size}" for p in MAIN_THREE))

    print("[3/3] rendering figures…")
    digests = {
        "fig1":  fig1_throughput(df),
        "fig2":  fig2_safety(df, ttc_samples),
        "fig3":  fig3_gridlock(df),
        "fig4":  fig4_cycle_time(df),
        "fig5":  fig5_fairness(df),
        "fig6":  fig6_runtime(df),
        "fig7":  fig7_ablation(df),
        "fig8":  fig8_seed_variance(df),
        "fig9":  fig9_traffic_heatmap(df,  map_letter="A", load="high"),
        "fig10": fig10_trajectories(df,    map_letter="A", load="high"),
        "fig11": fig11_snapshots(df,       map_letter="A", load="high"),
        "fig12": fig12_throughput_timeseries(df, runs, map_letter="A", load="high"),
        "fig13": fig13_dt_sensitivity(df),
        "fig14": fig14_bottleneck(df),
        "fig15": fig15_bursty(df),
        "fig16": fig16_s2_isolation(df),
        "fig17": fig17_routing_metrics(df),
    }

    write_report(df, digests)
    print(f"\n      Figures → {FIGS_DIR.relative_to(WS_ROOT)}/")
    print(f"      Report  → {REPORT_PATH.relative_to(WS_ROOT)}")


if __name__ == "__main__":
    main()
