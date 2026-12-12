"""Analysis B — eight-pattern recovery atlas and all-three recovery ordering."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .models import multinomial_logit_cluster


PAIR_ORDER_LABEL = {
    "ndvi_sm_tie_before_lst": "NDVI = SM < LST",
    "ndvi_lst_tie_before_sm": "NDVI = LST < SM",
    "lst_sm_tie_before_ndvi": "LST = SM < NDVI",
    "ndvi_lst_tie_after_sm": "SM < NDVI = LST",
    "ndvi_sm_tie_after_lst": "LST < NDVI = SM",
    "lst_sm_tie_after_ndvi": "NDVI < LST = SM",
    "ndvi_lt_lst_lt_sm": "NDVI < LST < SM",
    "ndvi_lt_sm_lt_lst": "NDVI < SM < LST",
    "lst_lt_ndvi_lt_sm": "LST < NDVI < SM",
    "lst_lt_sm_lt_ndvi": "LST < SM < NDVI",
    "sm_lt_ndvi_lt_lst": "SM < NDVI < LST",
    "sm_lt_lst_lt_ndvi": "SM < LST < NDVI",
    "all_equal": "All three same month",
}


def pattern_frame(events: pd.DataFrame) -> pd.DataFrame:
    d = events[events["eligible"] == 1].copy()
    triple = (
        d[["recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm"]]
        .fillna(-1)
        .astype(int)
    )
    lookup = {bits: name for name, bits in config.PATTERNS}
    d["pattern"] = [lookup.get(tuple(row), "unknown") for row in triple.to_numpy()]
    if (d["pattern"] == "unknown").any():
        raise ValueError("Eligible event has an undefined recovery pattern")
    order = [name for name, _ in config.PATTERNS]
    d["pattern_index"] = d["pattern"].map({name: i for i, name in enumerate(order)})
    return d


def order_category(row: pd.Series) -> str:
    x, y, z = int(row["rec_time_ndvi"]), int(row["rec_time_lst"]), int(row["rec_time_sm"])
    if x == y == z:
        return "all_equal"
    if x == y:
        return "ndvi_lst_tie_before_sm" if x < z else "ndvi_lst_tie_after_sm"
    if x == z:
        return "ndvi_sm_tie_before_lst" if x < y else "ndvi_sm_tie_after_lst"
    if y == z:
        return "lst_sm_tie_before_ndvi" if y < x else "lst_sm_tie_after_ndvi"
    names = ("ndvi", "lst", "sm")
    values = (x, y, z)
    order = sorted(range(3), key=lambda i: values[i])
    return f"{names[order[0]]}_lt_{names[order[1]]}_lt_{names[order[2]]}"


def _bootstrap_categorical(
    frame: pd.DataFrame,
    n_categories: int,
    n_boot: int,
    seed: int,
    reference: int = 0,
) -> dict:
    """Grid-cluster bootstrap for category shares, D differences and RRRs."""
    counts = np.bincount(frame["pattern_index"], minlength=n_categories).astype(float)
    n = len(frame)
    if n == 0:
        return {}
    codes, uniques = pd.factorize(frame["grid_key"], sort=True)
    rows_by_group = [np.where(codes == i)[0] for i in range(len(uniques))]
    categories = frame["pattern_index"].to_numpy(int)
    d_values = frame["D"].to_numpy(float)
    rng = np.random.default_rng(seed)
    share_draws = np.full((n_boot, n_categories), np.nan)
    rd_draws = np.full((n_boot, n_categories), np.nan)
    rrr_draws = np.full((n_boot, n_categories), np.nan)
    d1_share_draws = np.full((n_boot, n_categories), np.nan)
    kept = 0
    for b in range(n_boot):
        chosen = rng.integers(0, len(uniques), len(uniques))
        rows = np.concatenate([rows_by_group[i] for i in chosen])
        cat = categories[rows]
        dd = d_values[rows]
        nb = len(rows)
        c = np.bincount(cat, minlength=n_categories).astype(float)
        share_draws[b] = c / nb
        is1 = dd == 1
        is0 = dd == 0
        n1, n0 = int(is1.sum()), int(is0.sum())
        if n1 == 0 or n0 == 0:
            continue
        c1 = np.bincount(cat[is1], minlength=n_categories).astype(float)
        c0 = np.bincount(cat[is0], minlength=n_categories).astype(float)
        p1, p0 = c1 / n1, c0 / n0
        rd_draws[b] = p1 - p0
        d1_share_draws[b] = c1 / n1
        if c1[reference] > 0 and c0[reference] > 0:
            for k in range(n_categories):
                if c1[k] > 0 and c0[k] > 0:
                    rrr_draws[b, k] = (p1[k] / p1[reference]) / (
                        p0[k] / p0[reference]
                    )
        kept += 1

    def q(arr, lower=True):
        if not np.isfinite(arr).any():
            return np.nan
        return float(np.nanquantile(arr, 0.025 if lower else 0.975))

    out = {
        "share_ci_low": np.array([q(share_draws[:, k], True) for k in range(n_categories)]),
        "share_ci_high": np.array([q(share_draws[:, k], False) for k in range(n_categories)]),
        "rd_ci_low": np.array([q(rd_draws[:, k], True) for k in range(n_categories)]),
        "rd_ci_high": np.array([q(rd_draws[:, k], False) for k in range(n_categories)]),
        "rrr_ci_low": np.array([q(rrr_draws[:, k], True) for k in range(n_categories)]),
        "rrr_ci_high": np.array([q(rrr_draws[:, k], False) for k in range(n_categories)]),
        "d1_share_ci_low": np.array([q(d1_share_draws[:, k], True) for k in range(n_categories)]),
        "d1_share_ci_high": np.array([q(d1_share_draws[:, k], False) for k in range(n_categories)]),
        "bootstrap_draws": kept,
        "n_grids": int(len(uniques)),
    }
    return out


def _pattern_times(sub: pd.DataFrame, pattern: str) -> dict:
    bits = dict(config.PATTERNS)[pattern]
    out = {}
    for short, bit in zip(("ndvi", "lst", "sm"), bits):
        col = f"rec_time_{short}"
        recovered = sub[sub[f"recovery_achieved_{short}"] == 1][col].dropna()
        out[f"n_recovered_{short}"] = int(len(recovered))
        out[f"median_rec_time_{short}"] = (
            float(recovered.median()) if len(recovered) else np.nan
        )
        out[f"mean_rec_time_{short}"] = (
            float(recovered.mean()) if len(recovered) else np.nan
        )
        out[f"n_censored_{short}"] = int(
            (sub[f"recovery_achieved_{short}"] == 0).sum()
        )
    return out


def pattern_summary(
    patterns: pd.DataFrame,
    n_boot: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    order = [name for name, _ in config.PATTERNS]
    n_categories = len(order)
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        sub = patterns if basin == "POOLED" else patterns[patterns["basin"] == basin]
        if sub.empty:
            continue
        boot = _bootstrap_categorical(sub, n_categories, n_boot, seed + 7)
        n = len(sub)
        n1 = int((sub["D"] == 1).sum())
        n0 = int((sub["D"] == 0).sum())
        for k, name in enumerate(order):
            p = sub[sub["pattern"] == name]
            share = len(p) / n
            rd = (
                (len(p[p["D"] == 1]) / n1) - (len(p[p["D"] == 0]) / n0)
                if n1 and n0
                else np.nan
            )
            ref1 = int((sub[(sub["pattern"] == order[0]) & (sub["D"] == 1)]).shape[0])
            ref0 = int((sub[(sub["pattern"] == order[0]) & (sub["D"] == 0)]).shape[0])
            p1 = len(p[p["D"] == 1]) / n1 if n1 else np.nan
            p0 = len(p[p["D"] == 0]) / n0 if n0 else np.nan
            p1_ref = ref1 / n1 if n1 else np.nan
            p0_ref = ref0 / n0 if n0 else np.nan
            rrr = (
                (p1 / p1_ref) / (p0 / p0_ref)
                if p1_ref and p0_ref and p1 == p1 and p0 == p0
                else np.nan
            )
            row = {
                "basin": basin,
                "basin_label": config.BASIN_LABEL.get(basin, basin),
                "pattern": name,
                "pattern_label": config.PATTERN_LABEL[name],
                "n": len(p),
                "denominator_eligible": n,
                "pct_of_eligible": share,
                "pct_ci_low": boot["share_ci_low"][k],
                "pct_ci_high": boot["share_ci_high"][k],
                "n_D1": int((p["D"] == 1).sum()),
                "n_D0": int((p["D"] == 0).sum()),
                "pct_of_pattern_D1": float((p["D"] == 1).mean()) if len(p) else np.nan,
                "pct_of_pattern_D1_ci_low": boot["d1_share_ci_low"][k],
                "pct_of_pattern_D1_ci_high": boot["d1_share_ci_high"][k],
                "pct_of_D1": len(p[p["D"] == 1]) / n1 if n1 else np.nan,
                "pct_of_D0": len(p[p["D"] == 0]) / n0 if n0 else np.nan,
                "risk_difference_D1_minus_D0": rd,
                "risk_difference_ci_low": boot["rd_ci_low"][k],
                "risk_difference_ci_high": boot["rd_ci_high"][k],
                "rrr_vs_all_recovered_D1_vs_D0": rrr,
                "rrr_ci_low": boot["rrr_ci_low"][k],
                "rrr_ci_high": boot["rrr_ci_high"][k],
                "bootstrap_draws": boot["bootstrap_draws"],
                "n_grids": boot["n_grids"],
            }
            row.update(_pattern_times(p, name))
            rows.append(row)
    table = pd.DataFrame(rows)
    pooled = table[table["basin"] == "POOLED"].reset_index(drop=True)
    return pooled, table


def multinomial_association(
    patterns: pd.DataFrame,
) -> pd.DataFrame:
    order = [name for name, _ in config.PATTERNS]
    d = patterns.copy()
    d["D_x_S"] = d["D"] * d["S_z"]
    dummies = pd.get_dummies(d["basin"], prefix="basin", drop_first=True, dtype=float)
    d = pd.concat([d, dummies], axis=1)
    predictors = ["D", "S_z", "D_x_S", *dummies.columns]
    fit = multinomial_logit_cluster(
        d,
        outcome="pattern",
        classes=order,
        reference=order[0],
        predictors=predictors,
        group="grid_key",
    )
    table = fit.term_table("D")
    table["model"] = "multinomial logit; reference = all three recovered; S, D×S, basin FE adjusted"
    table["analytic_cluster"] = "grid"
    return table


def all_three_ordering(patterns: pd.DataFrame, n_boot: int, seed: int) -> pd.DataFrame:
    d = patterns[patterns["all3_rec_time"] == 1].copy()
    if len(d) != 7137:
        raise ValueError(f"Expected 7,137 all-three events, found {len(d)}")
    d["order_category"] = d.apply(order_category, axis=1)
    categories = list(PAIR_ORDER_LABEL)
    d["pattern_index"] = d["order_category"].map(
        {name: i for i, name in enumerate(categories)}
    )
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        sub = d if basin == "POOLED" else d[d["basin"] == basin]
        if sub.empty:
            continue
        sub = sub.copy()
        sub["pattern_index"] = sub["order_category"].map(
            {name: i for i, name in enumerate(categories)}
        )
        boot = _bootstrap_categorical(sub, len(categories), n_boot, seed + 11)
        n = len(sub)
        n1 = int((sub["D"] == 1).sum())
        n0 = int((sub["D"] == 0).sum())
        for k, name in enumerate(categories):
            p = sub[sub["order_category"] == name]
            rows.append(
                {
                    "basin": basin,
                    "order_category": name,
                    "order_label": PAIR_ORDER_LABEL[name],
                    "n": len(p),
                    "denominator_all3": n,
                    "pct_of_all3": len(p) / n,
                    "pct_ci_low": boot["share_ci_low"][k],
                    "pct_ci_high": boot["share_ci_high"][k],
                    "n_D1": int((p["D"] == 1).sum()),
                    "n_D0": int((p["D"] == 0).sum()),
                    "pct_of_pattern_D1": float((p["D"] == 1).mean()) if len(p) else np.nan,
                    "risk_difference_D1_minus_D0": (
                        len(p[p["D"] == 1]) / n1 - len(p[p["D"] == 0]) / n0
                        if n1 and n0
                        else np.nan
                    ),
                    "risk_difference_ci_low": boot["rd_ci_low"][k],
                    "risk_difference_ci_high": boot["rd_ci_high"][k],
                    "n_grids": boot["n_grids"],
                    "bootstrap_draws": boot["bootstrap_draws"],
                }
            )
    return pd.DataFrame(rows)


def ordering_summary(ordering: pd.DataFrame) -> pd.DataFrame:
    """Compact descriptive summaries of indicator ordering among the 7,137."""
    d = ordering[ordering["basin"] == "POOLED"].set_index("order_category")
    summaries = {
        "NDVI strictly earlier than both LST and SM": [
            "ndvi_lt_lst_lt_sm",
            "ndvi_lt_sm_lt_lst",
        ],
        "NDVI tied for earliest (with LST or SM)": [
            "ndvi_lst_tie_before_sm",
            "ndvi_sm_tie_before_lst",
        ],
        "SM strictly later than both NDVI and LST": [
            "ndvi_lt_lst_lt_sm",
            "lst_lt_ndvi_lt_sm",
        ],
        "SM tied for latest (with NDVI or LST)": [
            "lst_sm_tie_after_ndvi",
            "ndvi_sm_tie_after_lst",
        ],
        "NDVI earlier than or tied with SM": [
            "ndvi_lt_lst_lt_sm",
            "ndvi_lt_sm_lt_lst",
            "ndvi_sm_tie_before_lst",
            "ndvi_lst_tie_before_sm",
            "lst_sm_tie_after_ndvi",
            "ndvi_sm_tie_after_lst",
        ],
        "All three indicators same month": ["all_equal"],
        "At least one tie (any two or all three)": [
            name for name in PAIR_ORDER_LABEL if "tie" in name or name == "all_equal"
        ],
    }
    rows = []
    for label, cats in summaries.items():
        cats = sorted(set(cats))
        n = int(d.loc[d.index.intersection(cats), "n"].sum())
        rows.append(
            {
                "summary": label,
                "n": n,
                "denominator_all3": 7137,
                "pct": n / 7137,
                "categories": ";".join(cats),
            }
        )
    return pd.DataFrame(rows)
