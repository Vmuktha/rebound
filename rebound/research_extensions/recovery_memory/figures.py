"""Publication-quality figures for the Recovery Memory extension.

Every figure is generated from generated datasets, never from hand-entered
numbers. Twin-event panels always show real matched pairs with their event and
grid identifiers in the title.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import config

FIGDIR = config.OUT / "figures"
FIGDIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update(
    {
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "legend.fontsize": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)

C_EXPOSED = "#b2182b"
C_CONTROL = "#2166ac"


def _clean(ax):
    ax.grid(alpha=0.2, linewidth=0.5)


def twin_event_figure(pairs: pd.DataFrame, trajectories: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Plot one real within-grid pair. Returns the pair metadata used."""
    cand = pairs[(pairs["is_self_match"]) & (pairs["set"] == "A1_within_primary")].copy()
    used = None
    for _, pair in cand.iterrows():
        t1 = trajectories[trajectories["event_key"] == pair["exposed_event_key"]]
        t0 = trajectories[trajectories["event_key"] == pair["control_event_key"]]
        if t1.empty or t0.empty:
            continue
        o1 = t1[t1["observed"] == 1]
        o0 = t0[t0["observed"] == 1]
        if len(o1) < 10 or len(o0) < 10:
            continue
        if o1["ndvi"].notna().sum() < 8 or o0["ndvi"].notna().sum() < 8:
            continue
        used = pair
        break
    if used is None:
        return pd.DataFrame()
    t1 = trajectories[trajectories["event_key"] == used["exposed_event_key"]].sort_values("rel_month")
    t0 = trajectories[trajectories["event_key"] == used["control_event_key"]].sort_values("rel_month")
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True)
    panels = [
        ("rainfall", "Rainfall (mm month$^{-1}$)", axes[0, 0]),
        ("ndvi", "NDVI", axes[0, 1]),
        ("soil_moisture", "Soil moisture", axes[1, 0]),
        ("lst", "LST (°C)", axes[1, 1]),
    ]
    for col, ylabel, ax in panels:
        for frame, color, label, ls in [
            (t1, C_EXPOSED, "Unresolved history (D=1)", "-"),
            (t0, C_CONTROL, "Recovered history (D=0)", "--"),
        ]:
            obs = frame[frame["observed"] == 1]
            ax.plot(obs["rel_month"], obs[col], color=color, ls=ls, lw=1.6, marker="o", ms=2.5, label=label)
            if col in ("ndvi", "soil_moisture", "lst"):
                low = obs.get(f"rrm_low_{col}")
                high = obs.get(f"rrm_high_{col}")
                if low is not None and high is not None:
                    mask = low.notna() & high.notna()
                    if mask.any():
                        ax.fill_between(
                            obs.loc[mask, "rel_month"],
                            low[mask],
                            high[mask],
                            color=color,
                            alpha=0.10,
                            linewidth=0,
                        )
        ax.axvline(0, color="black", lw=0.8, ls=":")
        ax.set_ylabel(ylabel)
        _clean(ax)
    win = t1[t1["phase"] == "recovery_window"]
    if not win.empty:
        for ax in axes.ravel():
            ax.axvspan(win["rel_month"].min(), win["rel_month"].max(), color="grey", alpha=0.08, lw=0)
    axes[0, 0].legend(frameon=False, loc="upper left")
    for ax in axes[1, :]:
        ax.set_xlabel("Months relative to current stress start")
    fig.suptitle(
        f"Real within-grid pair {used['pair_id']} | {used['basin']} | grid {used['exposed_grid_id']}\n"
        f"exposed event {used['exposed_event_id']} ({str(used['exposed_start'])[:10]}) vs "
        f"control event {used['control_event_id']} ({str(used['control_start'])[:10]}); "
        f"|ΔS| = {used['abs_delta_S_z']:.3f} SD",
        fontsize=9,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(path)
    plt.close(fig)
    return pd.DataFrame([used])


def within_grid_figure(pairs: pd.DataFrame, effects: pd.DataFrame, path: Path) -> None:
    wp = pairs[pairs["set"] == "A1_within_primary"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    ax = axes[0]
    if not wp.empty:
        # Paired NDVI recovery completion (1 recovered, 0 not) per pair.
        for _, row in wp.iterrows():
            vals = [row["control_recovery_achieved_ndvi"], row["exposed_recovery_achieved_ndvi"]]
            if any(pd.isna(vals)):
                continue
            ax.plot([0, 1], vals, color=C_EXPOSED if vals[0] != vals[1] else "grey", alpha=0.25, lw=0.8)
        ax.set_xticks([0, 1], ["Recovered\nhistory (D=0)", "Unresolved\nhistory (D=1)"])
        ax.set_ylabel("NDVI recovery completion (0/1)")
        ax.set_title(f"Within-grid pairs (n={len(wp)}); lines are real pairs")
        _clean(ax)
    ax = axes[1]
    sub = effects[(effects["set"] == "A1_within_primary") & (effects["outcome"] == "recovery_achieved_ndvi") & (effects["basin"] != "POOLED")]
    if not sub.empty:
        y = np.arange(len(sub))
        ax.errorbar(
            sub["effect"] * 100,
            y,
            xerr=[(sub["effect"] - sub["ci_low"]) * 100, (sub["ci_high"] - sub["effect"]) * 100],
            fmt="o",
            color=C_EXPOSED,
            ecolor="black",
            capsize=2,
        )
        ax.set_yticks(y, sub["basin"])
        ax.axvline(0, color="black", lw=0.8)
        ax.set_xlabel("Risk difference in NDVI recovery completion (percentage points)")
        ax.set_title("Within-grid matched effect by basin")
        _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def recovery_time_figure(events: pd.DataFrame, path: Path) -> None:
    d = events[events["eligible"] == 1]
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.4), sharey=True)
    for ax, short, label in zip(axes, config.SHORT, ["NDVI", "LST", "Soil moisture"]):
        counts = []
        labels = []
        for dval, name in [(0, "D=0"), (1, "D=1")]:
            s = d.loc[d["D"] == dval, f"rec_time_{short}"].dropna()
            for month in range(2, 7):
                counts.append((s == month).sum())
                labels.append((dval, month))
        x = np.arange(5)
        c0 = counts[0:5]
        c1 = counts[5:10]
        ax.bar(x - 0.2, c0, width=0.4, color=C_CONTROL, label="Recovered history")
        ax.bar(x + 0.2, c1, width=0.4, color=C_EXPOSED, label="Unresolved history")
        ax.set_xticks(x, [str(m) for m in range(2, 7)])
        ax.set_xlabel("Recovery time (months)")
        ax.set_title(label)
        _clean(ax)
    axes[0].set_ylabel("Recovered events")
    axes[0].legend(frameon=False)
    fig.suptitle("Observed recovery times (recovered events only; non-recovery censored at 6 months)", fontsize=9)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(path)
    plt.close(fig)


def decoupling_figure(gap_dist: pd.DataFrame, patterns: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    ax = axes[0]
    g = gap_dist[gap_dist["basin"] == "POOLED"]
    if not g.empty:
        ax.bar(g["gap_months"], g["n"], color="#4d4d4d")
        for _, row in g.iterrows():
            ax.text(row["gap_months"], row["n"], f"{int(row['n'])}", ha="center", va="bottom", fontsize=7)
        ax.set_xlabel("Recovery-time gap: max − min (months)")
        ax.set_ylabel("Events (all three indicators recovered)")
        ax.set_title(f"Gap distribution (n={int(g['n'].sum())})")
        _clean(ax)
    ax = axes[1]
    p = patterns[patterns["basin"] == "POOLED"]
    if not p.empty:
        order = [
            "all_recovered", "none_recovered", "ndvi_only", "lst_only",
            "sm_only", "ndvi_lst", "ndvi_sm", "lst_sm",
        ]
        vals = [int(p.loc[p["pattern"] == name, "n"].sum()) for name in order]
        y = np.arange(len(order))
        ax.barh(y, vals, color="#4d4d4d")
        ax.set_yticks(y, order, fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel("Eligible events")
        ax.set_title("Eight observed multi-indicator patterns")
        _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def phase_space_figure(ps: pd.DataFrame, trajectories: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    ax = axes[0]
    complete = ps[ps["complete_consecutive"]].sort_values("event_key")
    shown = 0
    for _, row in complete.iterrows():
        if shown >= 6:
            break
        t = trajectories[trajectories["event_key"] == row["event_key"]].sort_values("rel_month")
        t = t[t["observed"] == 1]
        if len(t) < 10:
            continue
        pre = t[t["phase"] == "pre"]
        if len(pre) < 4:
            continue
        mu_n, sd_n = pre["ndvi"].mean(), pre["ndvi"].std(ddof=1)
        mu_s, sd_s = pre["soil_moisture"].mean(), pre["soil_moisture"].std(ddof=1)
        if not np.isfinite(sd_n) or not np.isfinite(sd_s) or sd_n <= 0 or sd_s <= 0:
            continue
        x = (t["soil_moisture"] - mu_s) / sd_s
        y = (t["ndvi"] - mu_n) / sd_n
        color = C_EXPOSED if row["D"] == 1 else C_CONTROL
        ax.plot(x, y, color=color, lw=1.0, alpha=0.8)
        ax.scatter(x.iloc[0], y.iloc[0], color=color, s=14, marker="o")
        # Direction arrows.
        for k in range(2, len(x) - 1, max(3, len(x) // 4)):
            ax.annotate(
                "",
                xy=(x.iloc[k + 1], y.iloc[k + 1]),
                xytext=(x.iloc[k], y.iloc[k]),
                arrowprops=dict(arrowstyle="->", color=color, lw=0.9),
            )
        shown += 1
    ax.axhline(0, color="grey", lw=0.6, ls=":")
    ax.axvline(0, color="grey", lw=0.6, ls=":")
    ax.set_xlabel("Soil moisture (z, pre-event reference)")
    ax.set_ylabel("NDVI (z, pre-event reference)")
    ax.set_title("Real gap-free trajectories; arrows show time")
    _clean(ax)
    ax = axes[1]
    if not complete.empty:
        bins = np.linspace(complete["loop_area_z"].min(), complete["loop_area_z"].max(), 20)
        ax.hist(complete["loop_area_z"], bins=bins, color="#4d4d4d")
        ax.axvline(0, color="black", lw=0.8)
        ax.set_xlabel("Normalised loop area (z-space)")
        ax.set_ylabel("Events")
        ax.set_title(f"Loop area (n={len(complete)} gap-free); exploratory")
        _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def compound_surface_figure(surface: pd.DataFrame, path: Path) -> None:
    if surface.empty:
        return
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    for dval, color, label in [(0, C_CONTROL, "Recovered history (D=0)"), (1, C_EXPOSED, "Unresolved history (D=1)")]:
        sub = surface[surface["D"] == dval].sort_values("S_z")
        ax.plot(sub["S_z"], sub["predicted_ndvi_completion"], color=color, lw=2, label=label)
        supported = sub[sub["supported"]]
        if not supported.empty:
            ax.fill_between(
                supported["S_z"],
                supported["predicted_ndvi_completion"] - 0.0,
                supported["predicted_ndvi_completion"],
                color=color,
                alpha=0.08,
            )
        unsupported = sub[~sub["supported"]]
        if not unsupported.empty:
            ax.plot(
                unsupported["S_z"],
                unsupported["predicted_ndvi_completion"],
                color=color,
                lw=2,
                ls=":",
                alpha=0.5,
            )
    ax.set_xlabel("Current-event severity (S, within-basin SD)")
    ax.set_ylabel("Predicted NDVI recovery completion")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False)
    ax.set_title("Compound-response surface; dotted = <20 observations per D cell")
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def cross_basin_forest(effects: pd.DataFrame, path: Path) -> None:
    sub = effects[
        (effects["outcome"] == "recovery_achieved_ndvi")
        & (effects["basin"] != "POOLED")
        & (effects["set"].isin(["A1_within_primary", "A2_between_primary"]))
    ].copy()
    if sub.empty:
        return
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    sets = ["A1_within_primary", "A2_between_primary"]
    colors = {sets[0]: "#762a83", sets[1]: "#1b7837"}
    for i, set_name in enumerate(sets):
        s = sub[sub["set"] == set_name].set_index("basin").reindex(list(config.BASINS))
        y = np.arange(len(s)) + (i - 0.5) * 0.25
        ax.errorbar(
            s["effect"] * 100,
            y,
            xerr=[(s["effect"] - s["ci_low"]) * 100, (s["ci_high"] - s["effect"]) * 100],
            fmt="o",
            color=colors[set_name],
            ecolor=colors[set_name],
            capsize=2,
            label="Within-grid self-match" if i == 0 else "Between-grid match",
        )
    ax.axvline(0, color="black", lw=0.8)
    ax.set_yticks(np.arange(len(config.BASINS)), [b.title() for b in config.BASINS])
    ax.set_xlabel("Risk difference in NDVI recovery completion (percentage points)")
    ax.legend(frameon=False)
    ax.set_title("Experiment A by basin, with 95% cluster-bootstrap intervals")
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def inherited_state_figure(events: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    counts = (
        events.groupby(["basin", "inherited_state"]).size().unstack(fill_value=0)
        .reindex(list(config.BASINS))
    )
    bottom = np.zeros(len(counts))
    colors = {"recovered": C_CONTROL, "unresolved": C_EXPOSED, "unknown": "lightgrey"}
    for state in ["recovered", "unresolved", "unknown"]:
        if state in counts:
            ax.bar(counts.index, counts[state], bottom=bottom, color=colors[state], label=state)
            bottom += counts[state].to_numpy()
    ax.set_ylabel("Grid-events")
    ax.set_title("Inherited-state classification (unknown is retained, never forced)")
    ax.legend(frameon=False)
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right")
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
