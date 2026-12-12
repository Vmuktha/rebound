"""Experiment D — validation, holdouts and negative controls.

Models are deliberately simple and pre-specified:

* baseline: current-event severity + pre-event controls;
* extended: baseline + inherited deficit D;
* interaction: extended + S x D (exploratory only).

The temporal split (<=2012 / >2012), six leave-one-basin-out folds and the
future-severity placebo follow the authoritative feasibility specification.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression

from . import config
from .experiment_c import CONTROLS, analysis_frame
from .stats import auc, brier, mae, rmse


def _frame(events: pd.DataFrame) -> pd.DataFrame:
    d = analysis_frame(events).copy()
    for basin in config.BASINS[1:]:
        d[f"basin_{basin}"] = (d["basin"] == basin).astype(float)
    return d


def _cols(baseline: bool = True, extended: bool = False, interaction: bool = False) -> list[str]:
    cols = ["S_z", *CONTROLS]
    cols += [f"month_{m}" for m in range(2, 13)]
    cols += [f"basin_{b}" for b in config.BASINS[1:]]
    if extended or interaction:
        cols += ["D"]
    if interaction:
        cols += ["D_x_S"]
    return cols


def _fit_binary(
    train: pd.DataFrame, test: pd.DataFrame, cols: list[str], outcome: str
) -> np.ndarray:
    model = LogisticRegression(max_iter=3000, C=1e6, solver="lbfgs")
    model.fit(train[cols].to_numpy(float), train[outcome].to_numpy(int))
    return model.predict_proba(test[cols].to_numpy(float))[:, 1]


def _fit_continuous(train: pd.DataFrame, test: pd.DataFrame, cols: list[str]) -> np.ndarray:
    model = LinearRegression()
    model.fit(train[cols].to_numpy(float), train["max_srri"].to_numpy(float))
    return model.predict(test[cols].to_numpy(float))


def _calibration(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    eps = 1e-6
    logit = np.log(np.clip(p, eps, 1 - eps) / (1 - np.clip(p, eps, 1 - eps)))
    try:
        model = LogisticRegression(max_iter=1000, C=1e6, solver="lbfgs")
        model.fit(logit.reshape(-1, 1), y)
        return float(model.coef_[0][0]), float(model.intercept_[0])
    except Exception:  # pragma: no cover - degenerate test split
        return np.nan, np.nan


def _metrics_binary(y: np.ndarray, p: np.ndarray, group: np.ndarray, seed: int) -> dict:
    base_auc = auc(y, p)
    base_brier = brier(y, p)
    slope, intercept = _calibration(y, p)
    rng = np.random.default_rng(seed)
    uniques = np.unique(group)
    idx_by = [np.where(group == g)[0] for g in uniques]
    draws = []
    for _ in range(400):
        idx = np.concatenate([idx_by[k] for k in rng.integers(0, len(uniques), len(uniques))])
        if len(np.unique(y[idx])) < 2:
            continue
        draws.append(auc(y[idx], p[idx]))
    return {
        "auc": base_auc,
        "brier": base_brier,
        "auc_ci_low": float(np.quantile(draws, 0.025)) if draws else np.nan,
        "auc_ci_high": float(np.quantile(draws, 0.975)) if draws else np.nan,
        "calibration_slope": slope,
        "calibration_intercept": intercept,
    }


def _metrics_continuous(y: np.ndarray, p: np.ndarray, group: np.ndarray, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    uniques = np.unique(group)
    idx_by = [np.where(group == g)[0] for g in uniques]
    draws = []
    for _ in range(500):
        idx = np.concatenate([idx_by[k] for k in rng.integers(0, len(uniques), len(uniques))])
        draws.append(rmse(y[idx], p[idx]))
    return {
        "rmse": rmse(y, p),
        "mae": mae(y, p),
        "rmse_ci_low": float(np.quantile(draws, 0.025)) if draws else np.nan,
        "rmse_ci_high": float(np.quantile(draws, 0.975)) if draws else np.nan,
    }


def _delta_ci(y: np.ndarray, p_base: np.ndarray, p_ext: np.ndarray, group: np.ndarray, binary: bool, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    uniques = np.unique(group)
    idx_by = [np.where(group == g)[0] for g in uniques]
    draws = []
    for _ in range(500):
        idx = np.concatenate([idx_by[k] for k in rng.integers(0, len(uniques), len(uniques))])
        if binary:
            if len(np.unique(y[idx])) < 2:
                continue
            draws.append(auc(y[idx], p_ext[idx]) - auc(y[idx], p_base[idx]))
        else:
            draws.append(rmse(y[idx], p_ext[idx]) - rmse(y[idx], p_base[idx]))
    return (
        float(np.quantile(draws, 0.025)) if draws else np.nan,
        float(np.quantile(draws, 0.975)) if draws else np.nan,
    )


def _eval_split(train: pd.DataFrame, test: pd.DataFrame, label: str) -> list[dict]:
    rows = []
    common = [c for c in _cols(extended=True) if c in train.columns and c in test.columns]
    binary_outcomes = [
        "recovery_achieved_ndvi",
        "recovery_achieved_lst",
        "recovery_achieved_sm",
    ]
    for k, outcome in enumerate(binary_outcomes):
        tr = train.dropna(subset=[outcome, *common])
        te = test.dropna(subset=[outcome, *common])
        if len(tr) < 50 or len(te) < 20 or te[outcome].nunique() < 2:
            continue
        p_base = _fit_binary(tr, te, _cols(extended=False), outcome)
        p_ext = _fit_binary(tr, te, _cols(extended=True), outcome)
        y = te[outcome].to_numpy(int)
        mb = _metrics_binary(y, p_base, te["grid_key"].to_numpy(), config.SEED + 101 + k * 3)
        me = _metrics_binary(y, p_ext, te["grid_key"].to_numpy(), config.SEED + 102 + k * 3)
        lo, hi = _delta_ci(
            y, p_base, p_ext, te["grid_key"].to_numpy(), True, config.SEED + 103 + k * 3
        )
        rows.append(
            {
                "analysis": label,
                "outcome": outcome,
                "outcome_type": "binary_completion",
                "metric": "auc",
                "n_train_period": len(train),
                "n_test_period": len(test),
                "n_train": len(tr),
                "n_test": len(te),
                "baseline": mb["auc"],
                "extended": me["auc"],
                "delta": me["auc"] - mb["auc"]
                if np.isfinite(mb["auc"]) and np.isfinite(me["auc"])
                else np.nan,
                "delta_ci_low": lo,
                "delta_ci_high": hi,
                "baseline_secondary": mb["brier"],
                "extended_secondary": me["brier"],
                "secondary_metric": "brier",
                "baseline_auc_ci_low": mb["auc_ci_low"],
                "baseline_auc_ci_high": mb["auc_ci_high"],
                "extended_auc_ci_low": me["auc_ci_low"],
                "extended_auc_ci_high": me["auc_ci_high"],
                "baseline_calibration_slope": mb["calibration_slope"],
                "extended_calibration_slope": me["calibration_slope"],
                "baseline_calibration_intercept": mb["calibration_intercept"],
                "extended_calibration_intercept": me["calibration_intercept"],
            }
        )
    tr = train.dropna(subset=["max_srri", *common])
    te = test.dropna(subset=["max_srri", *common])
    if len(tr) >= 50 and len(te) >= 20:
        p_base = _fit_continuous(tr, te, _cols(extended=False))
        p_ext = _fit_continuous(tr, te, _cols(extended=True))
        y = te["max_srri"].to_numpy(float)
        mb = _metrics_continuous(y, p_base, te["grid_key"].to_numpy(), config.SEED + 4)
        me = _metrics_continuous(y, p_ext, te["grid_key"].to_numpy(), config.SEED + 5)
        lo, hi = _delta_ci(y, p_base, p_ext, te["grid_key"].to_numpy(), False, config.SEED + 6)
        rows.append(
            {
                "analysis": label,
                "outcome": "max_srri",
                "outcome_type": "continuous_recovery_debt",
                "metric": "rmse",
                "n_train_period": len(train),
                "n_test_period": len(test),
                "n_train": len(tr),
                "n_test": len(te),
                "baseline": mb["rmse"],
                "extended": me["rmse"],
                "delta": me["rmse"] - mb["rmse"],
                "delta_ci_low": lo,
                "delta_ci_high": hi,
                "baseline_secondary": mb["mae"],
                "extended_secondary": me["mae"],
                "secondary_metric": "mae",
                "baseline_rmse_ci_low": mb["rmse_ci_low"],
                "baseline_rmse_ci_high": mb["rmse_ci_high"],
                "extended_rmse_ci_low": me["rmse_ci_low"],
                "extended_rmse_ci_high": me["rmse_ci_high"],
            }
        )
    return rows


def temporal_holdout(d: pd.DataFrame) -> pd.DataFrame:
    """Primary split plus the two pre-specified sensitivity splits.

    The feasibility specification fixes the primary split at <=2012 and lists
    <=2010 and <=2014 as sensitivity splits; all three are evaluated, and the
    primary split is labelled so it cannot be confused with the sensitivities.
    """
    rows = []
    splits = (
        (config.SPLIT_YEAR, f"temporal_train_le_{config.SPLIT_YEAR}", "primary"),
        (2010, "temporal_sens_train_le_2010", "sensitivity"),
        (2014, "temporal_sens_train_le_2014", "sensitivity"),
    )
    for year, label, role in splits:
        train = d[d["year"] <= year]
        test = d[d["year"] > year]
        piece = pd.DataFrame(_eval_split(train, test, label))
        if not piece.empty:
            piece["split_role"] = role
            rows.append(piece)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def lobo(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    oof = []
    for basin in config.BASINS:
        train = d[d["basin"] != basin]
        test = d[d["basin"] == basin]
        rows.extend(_eval_split(train, test, f"LOBO_test_{basin}"))
        cols = _cols(extended=True)
        tr = train.dropna(subset=["recovery_achieved_ndvi", *cols])
        te = test.dropna(subset=["recovery_achieved_ndvi", *cols])
        if len(tr) >= 50 and len(te) >= 20:
            p = _fit_binary(tr, te, cols, "recovery_achieved_ndvi")
            piece = te[["event_key", "basin", "grid_key", "recovery_achieved_ndvi"]].copy()
            piece["pred_extended"] = p
            p0 = _fit_binary(tr, te, _cols(extended=False), "recovery_achieved_ndvi")
            piece["pred_baseline"] = p0
            oof.append(piece)
    oof_df = pd.concat(oof, ignore_index=True) if oof else pd.DataFrame()
    return pd.DataFrame(rows), oof_df


def pooled_oof_metrics(oof: pd.DataFrame) -> pd.DataFrame:
    if oof.empty or oof["recovery_achieved_ndvi"].nunique() < 2:
        return pd.DataFrame()
    y = oof["recovery_achieved_ndvi"].to_numpy(int)
    mb = _metrics_binary(y, oof["pred_baseline"].to_numpy(), oof["grid_key"].to_numpy(), config.SEED + 7)
    me = _metrics_binary(y, oof["pred_extended"].to_numpy(), oof["grid_key"].to_numpy(), config.SEED + 8)
    lo, hi = _delta_ci(y, oof["pred_baseline"].to_numpy(), oof["pred_extended"].to_numpy(), oof["grid_key"].to_numpy(), True, config.SEED + 9)
    return pd.DataFrame(
        [
            {
                "analysis": "LOBO_pooled_out_of_fold",
                "outcome": "recovery_achieved_ndvi",
                "metric": "auc",
                "n_test": len(oof),
                "baseline": mb["auc"],
                "extended": me["auc"],
                "delta": me["auc"] - mb["auc"],
                "delta_ci_low": lo,
                "delta_ci_high": hi,
                "baseline_brier": mb["brier"],
                "extended_brier": me["brier"],
                "baseline_calibration_slope": mb["calibration_slope"],
                "extended_calibration_slope": me["calibration_slope"],
                "baseline_calibration_intercept": mb["calibration_intercept"],
                "extended_calibration_intercept": me["calibration_intercept"],
            }
        ]
    )


def permutation_placebo(d: pd.DataFrame, n_perm: int = config.PERMUTATIONS) -> tuple[pd.DataFrame, np.ndarray]:
    train = d[d["year"] <= config.SPLIT_YEAR].dropna(subset=["recovery_achieved_ndvi", *_cols(extended=True)]).copy()
    test = d[d["year"] > config.SPLIT_YEAR].dropna(subset=["recovery_achieved_ndvi", *_cols(extended=True)]).copy()
    cols_base = _cols(extended=False)
    cols_ext = _cols(extended=True)
    p_base = _fit_binary(train, test, cols_base, "recovery_achieved_ndvi")
    p_ext = _fit_binary(train, test, cols_ext, "recovery_achieved_ndvi")
    y = test["recovery_achieved_ndvi"].to_numpy(int)
    observed = auc(y, p_ext) - auc(y, p_base)
    rng = np.random.default_rng(config.SEED + 51)
    deltas = []
    for _ in range(n_perm):
        tr = train.copy()
        # Permute D within basin, preserving prevalence.
        tr["D"] = tr.groupby("basin")["D"].transform(lambda s: rng.permutation(s.to_numpy()))
        tr["D_x_S"] = tr["D"] * tr["S_z"]
        try:
            pe = _fit_binary(tr, test, cols_ext, "recovery_achieved_ndvi")
            deltas.append(auc(y, pe) - auc(y, p_base))
        except Exception:  # pragma: no cover
            continue
    deltas = np.asarray(deltas)
    p_value = float(np.mean(np.abs(deltas) >= abs(observed))) if len(deltas) else np.nan
    table = pd.DataFrame(
        [
            {
                "test": "permutation_D_within_basin",
                "n_test": len(test),
                "observed_delta_auc": observed,
                "permutations": len(deltas),
                "perm_mean": float(deltas.mean()) if len(deltas) else np.nan,
                "perm_sd": float(deltas.std(ddof=1)) if len(deltas) > 1 else np.nan,
                "perm_p_two_sided": p_value,
                "observed_percentile": float((deltas < observed).mean()) if len(deltas) else np.nan,
                "interpretation": "null distribution; D should not beat its own permutation systematically",
            }
        ]
    )
    return table, deltas


def future_placebo(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    # Valid placebo: future event severity, not derived from the current outcome.
    sub = d[d["next_event_assessable"] == 1].dropna(subset=["next_S_z", "recovery_achieved_ndvi", *_cols(extended=True)]).copy()
    train = sub[sub["year"] <= config.SPLIT_YEAR]
    test = sub[sub["year"] > config.SPLIT_YEAR]
    if len(train) >= 50 and len(test) >= 20 and test["recovery_achieved_ndvi"].nunique() > 1:
        cols = _cols(extended=False) + ["next_S_z"]
        p0 = _fit_binary(train, test, _cols(extended=False), "recovery_achieved_ndvi")
        p1 = _fit_binary(train, test, cols, "recovery_achieved_ndvi")
        y = test["recovery_achieved_ndvi"].to_numpy(int)
        rows.append(
            {
                "test": "future_event_severity_placebo",
                "n_total": len(sub),
                "n_train": len(train),
                "n_test": len(test),
                "baseline_auc": auc(y, p0),
                "placebo_auc": auc(y, p1),
                "delta_auc": auc(y, p1) - auc(y, p0),
                "interpretation": "should be near null; future severity is not a cause of current recovery",
            }
        )
    # Structural leakage positive control: next D is 1 - current NDVI non-recovery.
    sub2 = d[d["next_event_assessable"] == 1].dropna(subset=["next_D", "recovery_achieved_ndvi", *_cols(extended=True)]).copy()
    train2 = sub2[sub2["year"] <= config.SPLIT_YEAR]
    test2 = sub2[sub2["year"] > config.SPLIT_YEAR]
    if len(train2) >= 50 and len(test2) >= 20 and test2["recovery_achieved_ndvi"].nunique() > 1:
        cols = _cols(extended=False) + ["next_D"]
        p0 = _fit_binary(train2, test2, _cols(extended=False), "recovery_achieved_ndvi")
        p1 = _fit_binary(train2, test2, cols, "recovery_achieved_ndvi")
        y = test2["recovery_achieved_ndvi"].to_numpy(int)
        rows.append(
            {
                "test": "next_event_D_leakage_positive_control",
                "n_total": len(sub2),
                "n_train": len(train2),
                "n_test": len(test2),
                "baseline_auc": auc(y, p0),
                "placebo_auc": auc(y, p1),
                "delta_auc": auc(y, p1) - auc(y, p0),
                "interpretation": "NOT a valid placebo: next D is mechanically 1 - current NDVI recovery; strong performance confirms the leakage channel",
            }
        )
    # Historical comparison: the event two steps back.
    sub3 = d[d["prior2_known"] == 1].dropna(subset=["D_prev2", "recovery_achieved_ndvi", *_cols(extended=True)]).copy()
    train3 = sub3[sub3["year"] <= config.SPLIT_YEAR]
    test3 = sub3[sub3["year"] > config.SPLIT_YEAR]
    if len(train3) >= 50 and len(test3) >= 20 and test3["recovery_achieved_ndvi"].nunique() > 1:
        cols = _cols(extended=False) + ["D_prev2"]
        p0 = _fit_binary(train3, test3, _cols(extended=False), "recovery_achieved_ndvi")
        p1 = _fit_binary(train3, test3, cols, "recovery_achieved_ndvi")
        y = test3["recovery_achieved_ndvi"].to_numpy(int)
        rows.append(
            {
                "test": "prior2_historical_comparison",
                "n_total": len(sub3),
                "n_train": len(train3),
                "n_test": len(test3),
                "baseline_auc": auc(y, p0),
                "placebo_auc": auc(y, p1),
                "delta_auc": auc(y, p1) - auc(y, p0),
                "interpretation": "temporal-specificity check: a distant prior state should be weaker than the immediately preceding state",
            }
        )
    return pd.DataFrame(rows)


def next_d_relation(events: pd.DataFrame) -> pd.DataFrame:
    """Document the mechanical coupling that makes next-D unusable as a placebo."""
    d = events[
        (events["eligible"] == 1)
        & (events["next_event_assessable"] == 1)
        & events["next_D"].notna()
        & events["recovery_achieved_ndvi"].notna()
    ].copy()
    expected = 1.0 - d["recovery_achieved_ndvi"]
    mismatch = int((d["next_D"] != expected).sum())
    return pd.DataFrame(
        [
            {
                "n_eligible_with_next_assessable": int(
                    events[
                        (events["eligible"] == 1) & (events["next_event_assessable"] == 1)
                    ].shape[0]
                ),
                "n_with_both_next_D_and_current_outcome": len(d),
                "n_exact_complement": int((d["next_D"] == expected).sum()),
                "n_mismatch": mismatch,
                "exact_complement_share": float((d["next_D"] == expected).mean())
                if len(d)
                else np.nan,
                "interpretation": "next_D is mechanically 1 - current NDVI recovery; use as a leakage positive control, not a placebo",
            }
        ]
    )


def leakage_audit() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"feature": "D", "source": "immediately preceding event", "availability": "strictly before current stress start", "role": "primary predictor"},
            {"feature": "prior_max_srri", "source": "preceding event recovery window", "availability": "before current stress start", "role": "secondary exposure"},
            {"feature": "S_z", "source": "current event stress months", "availability": "current event, before recovery window", "role": "primary predictor"},
            {"feature": "stress_duration_months", "source": "current event boundaries", "availability": "known at stress end", "role": "control"},
            {"feature": "gap_months", "source": "prior window end to current start", "availability": "before current event", "role": "control"},
            {"feature": "pre12_obs", "source": "12 months before current start", "availability": "before current event", "role": "control"},
            {"feature": "pre_*_aligned", "source": "12 months before current start", "availability": "before current event", "role": "control"},
            {"feature": "month_start", "source": "current event calendar month", "availability": "known at event start", "role": "season control"},
            {"feature": "max_srri / recovery flags", "source": "current recovery window", "availability": "outcome", "role": "OUTCOME - never a predictor"},
            {"feature": "AFRI / lambda_r / grid SRRI", "source": "Stage 3 aggregates of recovery outcomes", "availability": "outcome-derived", "role": "EXCLUDED from primary models"},
            {"feature": "next_D", "source": "next event's inherited state", "availability": "mechanically depends on current outcome", "role": "leakage positive control only"},
        ]
    )
