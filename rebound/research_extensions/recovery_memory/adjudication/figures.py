"""Publication-quality figures for the v1.1 adjudication."""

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

C_WITHIN = "#b2182b"
C_BETWEEN = "#2166ac"
C_ALL = "#4d4d4d"
C_ACCENT = "#ef8a62"


def _clean(ax):
    ax.grid(alpha=0.2, linewidth=0.5, axis="x")


def adjusted_within_figure(adjustment: pd.DataFrame, path: Path) -> None:
    d = adjustment[adjustment["analysis_set"] == config.WITHIN_SET].copy()
    order = [name for name, _, _ in config.MODELS]
    d = d.set_index("model").loc[order].reset_index()
    between = adjustment[
        (adjustment["analysis_set"] == config.BETWEEN_SET)
        & (adjustment["model"] == "Model 0")
    ].iloc[0]
    allp = adjustment[
        (adjustment["analysis_set"] == config.ALL_PAIRS_SET)
        & (adjustment["model"] == "Model 0")
    ].iloc[0]
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    y = np.arange(len(d))[::-1]
    ax.errorbar(
        d["risk_difference"],
        y,
        xerr=[
            d["risk_difference"] - d["ci_low"],
            d["ci_high"] - d["risk_difference"],
        ],
        fmt="o",
        color=C_WITHIN,
        ecolor=C_WITHIN,
        capsize=3,
        ms=5,
        lw=1.6,
    )
    ax.axvline(0, color="black", lw=0.8, ls=":")
    ax.axvline(
        between["risk_difference"],
        color=C_BETWEEN,
        lw=1.0,
        ls="--",
        label=f"Between-grid unadjusted ({between['risk_difference']:+.3f})",
    )
    ax.axvline(
        allp["risk_difference"],
        color=C_ALL,
        lw=1.0,
        ls="-.",
        label=f"All-pairs unadjusted ({allp['risk_difference']:+.3f})",
    )
    labels = []
    for _, row in d.iterrows():
        labels.append(
            f"{row['model']}: {row['model_label']}\n"
            f"RD {row['risk_difference']:+.3f} "
            f"[{row['ci_low']:+.3f}, {row['ci_high']:+.3f}]"
        )
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("NDVI completion risk difference (D1 − D0)")
    ax.set_title(
        "Within-grid adjustment does not materially attenuate the matched contrast\n"
        f"363 pairs, 358 unique grids, 141 discordant pairs; grid-cluster bootstrap"
    )
    ax.legend(frameon=False, loc="lower left", fontsize=7)
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def pattern_figure(patterns: pd.DataFrame, path: Path) -> None:
    d = patterns.copy()
    d["short"] = d["pattern_label"].str.replace(" (", "\n(", regex=False)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8), sharey=True)
    y = np.arange(len(d))[::-1]
    ax = axes[0]
    ax.errorbar(
        d["pct_of_eligible"] * 100,
        y,
        xerr=[
            (d["pct_of_eligible"] - d["pct_ci_low"]) * 100,
            (d["pct_ci_high"] - d["pct_of_eligible"]) * 100,
        ],
        fmt="o",
        color=C_ALL,
        capsize=3,
        ms=4,
        lw=1.4,
    )
    for yi, (_, row) in zip(y, d.iterrows()):
        ax.text(
            row["pct_of_eligible"] * 100 + 0.6,
            yi,
            f"n={int(row['n']):,}",
            va="center",
            fontsize=7,
            color="#333333",
        )
    ax.set_yticks(y)
    ax.set_yticklabels(d["short"], fontsize=7.5)
    ax.set_xlabel("Share of 13,123 eligible events (%)")
    ax.set_title("Eight mutually exclusive recovery patterns")
    _clean(ax)

    ax = axes[1]
    colors = [C_WITHIN if v > 0 else C_BETWEEN for v in d["risk_difference_D1_minus_D0"]]
    for yi, (_, row), color in zip(y, d.iterrows(), colors):
        x = row["risk_difference_D1_minus_D0"] * 100
        ax.errorbar(
            [x],
            [yi],
            xerr=[
                [(row["risk_difference_D1_minus_D0"] - row["risk_difference_ci_low"]) * 100],
                [(row["risk_difference_ci_high"] - row["risk_difference_D1_minus_D0"]) * 100],
            ],
            fmt="o",
            color=color,
            ecolor=color,
            capsize=3,
            ms=4,
            lw=1.6,
        )
    ax.axvline(0, color="black", lw=0.8, ls=":")
    ax.set_xlabel("D1 − D0 pattern probability (percentage points)")
    ax.set_title("Inherited-state difference by pattern")
    _clean(ax)
    fig.suptitle(
        "Recovery-pattern atlas: denominator is all 13,123 eligible events; "
        "all_recovered contains the 7,137 all-three subset",
        fontsize=9,
        y=1.02,
    )
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def basin_pattern_figure(patterns: pd.DataFrame, path: Path) -> None:
    order = [name for name, _ in config.PATTERNS]
    basins = list(config.BASINS)
    matrix = np.full((len(basins), len(order)), np.nan)
    counts = np.zeros_like(matrix)
    for i, basin in enumerate(basins):
        sub = patterns[patterns["basin"] == basin]
        for j, name in enumerate(order):
            row = sub[sub["pattern"] == name]
            if len(row):
                matrix[i, j] = float(row["pct_of_eligible"].iloc[0]) * 100
                counts[i, j] = int(row["n"].iloc[0])
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    im = ax.imshow(matrix, cmap="YlOrRd", aspect="auto", vmin=0, vmax=np.nanmax(matrix))
    ax.set_xticks(np.arange(len(order)))
    ax.set_xticklabels(
        [config.PATTERN_LABEL[name].replace(" (", "\n(") for name in order],
        rotation=35,
        ha="right",
        fontsize=7.5,
    )
    ax.set_yticks(np.arange(len(basins)))
    ax.set_yticklabels([config.BASIN_LABEL[b] for b in basins], fontsize=8)
    for i in range(len(basins)):
        for j in range(len(order)):
            if np.isfinite(matrix[i, j]):
                color = "white" if matrix[i, j] > np.nanmax(matrix) * 0.6 else "black"
                ax.text(
                    j,
                    i,
                    f"{matrix[i, j]:.1f}%\n(n={int(counts[i, j]):,})",
                    ha="center",
                    va="center",
                    fontsize=6.2,
                    color=color,
                )
    ax.set_title(
        "Basin-specific recovery-pattern distribution\n"
        "Rows sum to 100% within basin; Mahanadi is a limited-AOI pilot"
    )
    fig.colorbar(im, ax=ax, label="% of eligible events in basin", shrink=0.8)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def decomposition_figure(decomposition: pd.DataFrame, path: Path) -> None:
    d = decomposition.copy()
    colors = [
        C_ALL,
        C_BETWEEN,
        C_WITHIN,
        C_WITHIN,
        C_WITHIN,
        C_ALL,
    ]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    y = np.arange(len(d))[::-1]
    for yi, (_, row), color in zip(y, d.iterrows(), colors):
        ax.errorbar(
            [row["risk_difference"]],
            [yi],
            xerr=[
                [row["risk_difference"] - row["ci_low"]],
                [row["ci_high"] - row["risk_difference"]],
            ],
            fmt="o",
            color=color,
            ecolor=color,
            capsize=3,
            ms=5,
            lw=1.8,
        )
    ax.axvline(0, color="black", lw=0.8, ls=":")
    labels = []
    for _, row in d.iterrows():
        labels.append(
            f"{row['comparison']}\n"
            f"n={int(row['n_pairs']):,} pairs / {int(row['n_events']):,} events"
        )
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.5)
    ax.set_xlabel("NDVI completion risk difference (D1 − D0)")
    ax.set_title(
        "Spatial versus longitudinal decomposition\n"
        "Intervals are grid-cluster bootstrap; designs are not interchangeable estimands"
    )
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def ordering_figure(ordering: pd.DataFrame, path: Path) -> None:
    d = ordering[ordering["basin"] == "POOLED"].copy()
    d = d.sort_values("pct_of_all3", ascending=True)
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    colors = [
        C_ACCENT if ("tie" in name or name == "all_equal") else C_BETWEEN
        for name in d["order_category"]
    ]
    y = np.arange(len(d))
    ax.barh(y, d["pct_of_all3"] * 100, color=colors, alpha=0.85)
    for yi, (_, row) in zip(y, d.iterrows()):
        ax.text(
            row["pct_of_all3"] * 100 + 0.4,
            yi,
            f"{row['pct_of_all3'] * 100:.1f}% (n={int(row['n']):,})",
            va="center",
            fontsize=7,
        )
    ax.set_yticks(y)
    ax.set_yticklabels(d["order_label"], fontsize=7.5)
    ax.set_xlabel("Share of 7,137 all-three-recovered events (%)")
    ax.set_title(
        "Indicator recovery ordering among all-three-recovered events\n"
        "Orange = at least one tie; blue = strict ordering"
    )
    _clean(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
