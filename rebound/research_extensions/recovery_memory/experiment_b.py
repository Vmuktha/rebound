"""Experiment B — multi-indicator recovery decoupling.

B1: the recovery-time gap (max - min) among events where all three recovery
times are genuinely observed. B2: the eight mutually exclusive recovery
patterns. Both analyses keep the all-three selection explicit and never treat
a missing recovery as an infinite time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import config
from .stats import logit_cluster, ols_cluster, sigmoid

PATTERNS = [
    ("all_recovered", (1, 1, 1)),
    ("none_recovered", (0, 0, 0)),
    ("ndvi_only", (1, 0, 0)),
    ("lst_only", (0, 1, 0)),
    ("sm_only", (0, 0, 1)),
    ("ndvi_lst", (1, 1, 0)),
    ("ndvi_sm", (1, 0, 1)),
    ("lst_sm", (0, 1, 1)),
]


def gap_dataset(events: pd.DataFrame) -> pd.DataFrame:
    d = events[(events["eligible"] == 1) & (events["all3_rec_time"] == 1)].copy()
    d["gap"] = d["recovery_time_gap"] if "recovery_time_gap" in d.columns else d["rec_time_gap"]
    d = d[d["gap"].notna()]
    d["gap"] = d["gap"].astype(int)
    return d


def gap_distribution(gap: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = gap if basin == "POOLED" else gap[gap["basin"] == basin]
        if d.empty:
            continue
        counts = d["gap"].value_counts().sort_index()
        for value in range(0, 5):
            n = int(counts.get(value, 0))
            rows.append(
                {
                    "basin": basin,
                    "gap_months": value,
                    "n": n,
                    "pct_of_all3": n / len(d) if len(d) else np.nan,
                    "n_all3": len(d),
                    "mean_gap": d["gap"].mean(),
                    "median_gap": d["gap"].median(),
                    "sd_gap": d["gap"].std(ddof=1),
                }
            )
    return pd.DataFrame(rows)


def gap_high_probability(gap: pd.DataFrame, n_boot: int = 1000) -> pd.DataFrame:
    """Pre-specified summary: P(gap >= 2) by inherited state, with cluster CI."""
    rows = []
    rng = np.random.default_rng(config.SEED + 21)
    for basin in list(config.BASINS) + ["POOLED"]:
        d = gap if basin == "POOLED" else gap[gap["basin"] == basin]
        if d.empty:
            continue
        hi = (d["gap"] >= 2).astype(float)
        d = d.assign(high_gap=hi)
        a = d.loc[d["D"] == 1, "high_gap"]
        b = d.loc[d["D"] == 0, "high_gap"]
        p1 = float(a.mean()) if len(a) else np.nan
        p0 = float(b.mean()) if len(b) else np.nan
        rd = p1 - p0 if np.isfinite(p1) and np.isfinite(p0) else np.nan
        groups = d["grid_key"].to_numpy()
        uniques = np.unique(groups)
        idx_by = {g: np.where(groups == g)[0] for g in uniques}
        draws = []
        for _ in range(n_boot):
            chosen = rng.choice(uniques, len(uniques), replace=True)
            idx = np.concatenate([idx_by[g] for g in chosen])
            db = d.iloc[idx]
            q1 = db.loc[db["D"] == 1, "high_gap"]
            q0 = db.loc[db["D"] == 0, "high_gap"]
            if len(q1) and len(q0):
                draws.append(float(q1.mean() - q0.mean()))
        draws = np.asarray(draws)
        rows.append(
            {
                "basin": basin,
                "n_all3": len(d),
                "n_D1": int((d["D"] == 1).sum()),
                "n_D0": int((d["D"] == 0).sum()),
                "p_gap_ge2_D1": p1,
                "p_gap_ge2_D0": p0,
                "risk_difference": rd,
                "ci_low": float(np.quantile(draws, 0.025)) if len(draws) else np.nan,
                "ci_high": float(np.quantile(draws, 0.975)) if len(draws) else np.nan,
                "bootstrap_draws": len(draws),
                "n_clusters": int(d["grid_key"].nunique()),
                "note": "pre-specified summary of the ordinal gap distribution; cluster bootstrap by grid",
            }
        )
    return pd.DataFrame(rows)


def gap_models(gap: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = gap if basin == "POOLED" else gap[gap["basin"] == basin]
        if len(d) < 30:
            continue
        d = d.copy()
        d["D_x_S"] = d["D"] * d["S_z"]
        cols = ["D", "S_z", "D_x_S"]
        if basin == "POOLED":
            dummies = pd.get_dummies(d["basin"], prefix="basin", drop_first=True, dtype=float)
            d = pd.concat([d, dummies], axis=1)
            cols += list(dummies.columns)
        fit = ols_cluster(d, "gap", cols, group="grid_key")
        for term in ["D", "S_z", "D_x_S"]:
            if term in fit.names:
                est = fit.get(term)
                rows.append(
                    {
                        "basin": basin,
                        "model": "OLS_gap_0_4",
                        "term": term,
                        "estimate": est["estimate"],
                        "std_error": est["std_error"],
                        "ci_low": est["ci_low"],
                        "ci_high": est["ci_high"],
                        "n": fit.n,
                        "n_clusters": fit.n_groups,
                        "r2": fit.extra["r2"],
                        "role": "sensitivity",
                        "note": "OLS sensitivity for the mean gap in months; cluster-robust by grid",
                    }
                )
    return pd.DataFrame(rows)


def _fit_ordered_logit(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, bool]:
    K = int(y.max()) + 1
    n, p = X.shape
    freq = np.bincount(y, minlength=K) / n
    cum = np.cumsum(freq)[:-1]
    tau0 = np.log(np.clip(cum[0], 1e-6, 1 - 1e-6) / np.clip(1 - cum[0], 1e-6, 1))
    if K > 2:
        taus = np.log(np.clip(cum, 1e-6, 1 - 1e-6) / np.clip(1 - cum, 1e-6, 1))
        deltas = np.diff(taus)
        init = np.concatenate([np.zeros(p), [tau0], np.log(np.clip(deltas, 1e-4, None))])
    else:
        init = np.concatenate([np.zeros(p), [tau0]])

    def unpack(params):
        beta = params[:p]
        tau_start = params[p]
        if K > 2:
            tau = tau_start + np.concatenate([[0.0], np.cumsum(np.exp(params[p + 1 :]))])
        else:
            tau = np.array([tau_start])
        return beta, tau

    def nll(params):
        beta, tau = unpack(params)
        eta = X @ beta
        cdf = sigmoid(tau[None, :] - eta[:, None])
        pmf = np.diff(
            np.column_stack([np.zeros(n), cdf, np.ones(n)]), axis=1
        )
        return -float(np.log(np.clip(pmf[np.arange(n), y], 1e-12, None)).sum())

    res = minimize(nll, init, method="L-BFGS-B", options={"maxiter": 2000})
    return res.x, bool(res.success)


def ordered_logit_sensitivity(gap: pd.DataFrame, n_boot: int = 200) -> pd.DataFrame:
    """Proportional-odds sensitivity with a grid-cluster bootstrap CI."""
    rows = []
    for basin in ["POOLED"]:
        d = gap.copy()
        d["D_x_S"] = d["D"] * d["S_z"]
        dummies = pd.get_dummies(d["basin"], prefix="basin", drop_first=True, dtype=float)
        d = pd.concat([d, dummies], axis=1)
        cols = ["D", "S_z", "D_x_S"] + list(dummies.columns)
        X = np.column_stack([np.ones(len(d)), d[cols].to_numpy(float)])
        y = d["gap"].to_numpy(int)
        params, ok = _fit_ordered_logit(y, X)
        beta = params[1]
        rng = np.random.default_rng(config.SEED + 31)
        groups = d["grid_key"].to_numpy()
        uniques = np.unique(groups)
        draws = []
        for _ in range(n_boot):
            chosen = rng.choice(uniques, len(uniques), replace=True)
            idx = np.concatenate([np.where(groups == g)[0] for g in chosen])
            db = d.iloc[idx]
            if db["gap"].nunique() < 5:
                continue
            Xb = np.column_stack([np.ones(len(db)), db[cols].to_numpy(float)])
            yb = db["gap"].to_numpy(int)
            try:
                pb, okb = _fit_ordered_logit(yb, Xb)
                if okb:
                    draws.append(pb[1])
            except Exception:  # pragma: no cover
                continue
        draws = np.asarray(draws)
        rows.append(
            {
                "basin": basin,
                "model": "ordered_logit_gap",
                "term": "D",
                "estimate": float(beta),
                "odds_ratio": float(np.exp(beta)),
                "bootstrap_draws": len(draws),
                "ci_low_log_odds": float(np.quantile(draws, 0.025)) if len(draws) else np.nan,
                "ci_high_log_odds": float(np.quantile(draws, 0.975)) if len(draws) else np.nan,
                "ci_low_odds_ratio": float(np.exp(np.quantile(draws, 0.025))) if len(draws) else np.nan,
                "ci_high_odds_ratio": float(np.exp(np.quantile(draws, 0.975))) if len(draws) else np.nan,
                "n": len(d),
                "n_clusters": int(d["grid_key"].nunique()),
                "converged": ok,
                "role": "primary",
                "note": "ordinal logit of gap 0-4 on D, S and D×S with basin FE; cluster bootstrap CI; OLS is sensitivity",
            }
        )
    return pd.DataFrame(rows)


def pattern_dataset(events: pd.DataFrame) -> pd.DataFrame:
    d = events[events["eligible"] == 1].copy()
    triple = d[["recovery_achieved_ndvi", "recovery_achieved_lst", "recovery_achieved_sm"]].fillna(-1).astype(int)
    lookup = {bits: name for name, bits in PATTERNS}
    d["pattern"] = [lookup.get(tuple(row), "unknown") for row in triple.to_numpy()]
    return d


def pattern_distribution(patterns: pd.DataFrame) -> pd.DataFrame:
    rows = []
    order = [name for name, _ in PATTERNS]
    for basin in list(config.BASINS) + ["POOLED"]:
        d = patterns if basin == "POOLED" else patterns[patterns["basin"] == basin]
        if d.empty:
            continue
        for name in order:
            sub = d[d["pattern"] == name]
            rows.append(
                {
                    "basin": basin,
                    "pattern": name,
                    "n": len(sub),
                    "pct_of_eligible": len(sub) / len(d),
                    "n_D1": int((sub["D"] == 1).sum()),
                    "n_D0": int((sub["D"] == 0).sum()),
                    "pct_D1": (sub["D"] == 1).mean() if len(sub) else np.nan,
                    "pct_D0": (sub["D"] == 0).mean() if len(sub) else np.nan,
                }
            )
    return pd.DataFrame(rows)


def multinomial_models(patterns: pd.DataFrame, n_boot: int = 200) -> pd.DataFrame:
    from sklearn.linear_model import LogisticRegression

    order = [name for name, _ in PATTERNS]
    d = patterns[patterns["pattern"] != "unknown"].copy()
    d["D_x_S"] = d["D"] * d["S_z"]
    dummies = pd.get_dummies(d["basin"], prefix="basin", drop_first=True, dtype=float)
    d = pd.concat([d, dummies], axis=1)
    feature_cols = ["D", "S_z", "D_x_S"] + list(dummies.columns)
    y = d["pattern"].map({name: i for i, name in enumerate(order)}).to_numpy(int)
    # Use all_recovered (index 0) as the reference class.
    X = np.column_stack([np.ones(len(d)), d[feature_cols].to_numpy(float)])

    def fit_coef(Xm, ym):
        model = LogisticRegression(
            multi_class="multinomial", solver="lbfgs", max_iter=3000, C=1e6, fit_intercept=False
        )
        model.fit(Xm, ym)
        # classes_ sorted; coefficient row i corresponds to class i.
        coef = np.zeros((len(order), Xm.shape[1]))
        for i, cls in enumerate(model.classes_):
            coef[int(cls)] = model.coef_[i]
        return coef, model.classes_

    coef, _ = fit_coef(X, y)
    rng = np.random.default_rng(config.SEED + 41)
    groups = d["grid_key"].to_numpy()
    uniques = np.unique(groups)
    draws = []
    for _ in range(n_boot):
        chosen = rng.choice(uniques, len(uniques), replace=True)
        idx = np.concatenate([np.where(groups == g)[0] for g in chosen])
        db = d.iloc[idx]
        yb = db["pattern"].map({name: i for i, name in enumerate(order)}).to_numpy(int)
        if len(np.unique(yb)) < len(order):
            continue
        Xb = np.column_stack([np.ones(len(db)), db[feature_cols].to_numpy(float)])
        try:
            cb, _ = fit_coef(Xb, yb)
            draws.append(cb)
        except Exception:  # pragma: no cover
            continue
    draws = np.stack(draws) if draws else np.zeros((0, len(order), X.shape[1]))
    rows = []
    for i, name in enumerate(order):
        if i == 0:
            continue
        est = coef[i, 1]  # D coefficient
        draws_i = draws[:, i, 1] if len(draws) else np.array([])
        rows.append(
            {
                "pattern_vs_all_recovered": name,
                "term": "D",
                "log_odds": float(est),
                "odds_ratio": float(np.exp(est)),
                "ci_low_log_odds": float(np.quantile(draws_i, 0.025)) if len(draws_i) else np.nan,
                "ci_high_log_odds": float(np.quantile(draws_i, 0.975)) if len(draws_i) else np.nan,
                "ci_low_odds_ratio": float(np.exp(np.quantile(draws_i, 0.025))) if len(draws_i) else np.nan,
                "ci_high_odds_ratio": float(np.exp(np.quantile(draws_i, 0.975))) if len(draws_i) else np.nan,
                "bootstrap_draws": int(len(draws_i)),
                "n": len(d),
                "note": "multinomial logit, reference = all three recovered; cluster bootstrap by grid",
            }
        )
    return pd.DataFrame(rows)


def indicator_time_summary(events: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in list(config.BASINS) + ["POOLED"]:
        d = events[events["eligible"] == 1]
        d = d if basin == "POOLED" else d[d["basin"] == basin]
        for short in config.SHORT:
            s = d[f"rec_time_{short}"].dropna()
            rows.append(
                {
                    "basin": basin,
                    "indicator": short,
                    "n_recovered": len(s),
                    "mean_months": s.mean(),
                    "median_months": s.median(),
                    "p25": s.quantile(0.25),
                    "p75": s.quantile(0.75),
                    "min": s.min(),
                    "max": s.max(),
                }
            )
    return pd.DataFrame(rows)
