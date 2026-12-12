"""Small, dependency-light statistical helpers.

The environment does not include statsmodels or lifelines. These routines
implement ordinary least squares and logistic regression with cluster-robust
sandwich covariance, plus the metrics used for validation. Formulas follow
Cameron & Miller (2015) for the cluster sandwich and standard IRLS for the
logit fit.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Fit:
    params: np.ndarray
    se: np.ndarray
    n: int
    n_groups: int
    names: list[str]
    cov: np.ndarray
    extra: dict

    def table(self) -> pd.DataFrame:
        z = self.params / np.where(self.se > 0, self.se, np.nan)
        out = pd.DataFrame(
            {
                "term": self.names,
                "estimate": self.params,
                "std_error": self.se,
                "z": z,
                "ci_low": self.params - 1.959963984540054 * self.se,
                "ci_high": self.params + 1.959963984540054 * self.se,
            }
        )
        return out

    def get(self, name: str) -> dict:
        i = self.names.index(name)
        return {
            "estimate": float(self.params[i]),
            "std_error": float(self.se[i]),
            "ci_low": float(self.params[i] - 1.959963984540054 * self.se[i]),
            "ci_high": float(self.params[i] + 1.959963984540054 * self.se[i]),
        }


def design_matrix(frame: pd.DataFrame, columns: list[str], add_const: bool = True) -> np.ndarray:
    parts = []
    if add_const:
        parts.append(np.ones((len(frame), 1)))
    for c in columns:
        values = frame[c].to_numpy(dtype=float)
        parts.append(values.reshape(-1, 1))
    return np.hstack(parts)


def _cluster_meat(scores: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, int]:
    uniques, codes = np.unique(groups, return_inverse=True)
    meat = np.zeros((scores.shape[1], scores.shape[1]))
    for code in range(len(uniques)):
        s = scores[codes == code].sum(axis=0)
        meat += np.outer(s, s)
    return meat, len(uniques)


def ols_cluster(
    frame: pd.DataFrame,
    y: str,
    columns: list[str],
    group: str = "grid_key",
    add_const: bool = True,
) -> Fit:
    data = frame[[y, group, *columns]].dropna()
    X = design_matrix(data, columns, add_const=add_const)
    yv = data[y].to_numpy(dtype=float)
    groups = data[group].to_numpy()
    names = (["const"] if add_const else []) + columns
    xtx_inv = np.linalg.pinv(X.T @ X)
    beta = xtx_inv @ X.T @ yv
    resid = yv - X @ beta
    scores = X * resid[:, None]
    meat, n_groups = _cluster_meat(scores, groups)
    n, k = X.shape
    if n_groups > 1 and n > k:
        correction = (n_groups / (n_groups - 1)) * ((n - 1) / (n - k))
    else:
        correction = 1.0
    cov = xtx_inv @ meat @ xtx_inv * correction
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    tss = float(((yv - yv.mean()) ** 2).sum())
    rss = float((resid**2).sum())
    r2 = 1 - rss / tss if tss > 0 else np.nan
    return Fit(
        params=beta,
        se=se,
        n=n,
        n_groups=n_groups,
        names=names,
        cov=cov,
        extra={"r2": r2, "rss": rss, "tss": tss},
    )


def sigmoid(x: np.ndarray) -> np.ndarray:
    out = np.empty_like(x, dtype=float)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ez = np.exp(x[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit_cluster(
    frame: pd.DataFrame,
    y: str,
    columns: list[str],
    group: str = "grid_key",
    add_const: bool = True,
    ridge: float = 1e-6,
    max_iter: int = 60,
) -> Fit:
    data = frame[[y, group, *columns]].dropna()
    X = design_matrix(data, columns, add_const=add_const)
    yv = data[y].to_numpy(dtype=float)
    groups = data[group].to_numpy()
    names = (["const"] if add_const else []) + columns
    beta = np.zeros(X.shape[1])
    converged = False
    for _ in range(max_iter):
        eta = X @ beta
        p = sigmoid(eta)
        w = np.clip(p * (1 - p), 1e-8, None)
        z = eta + (yv - p) / w
        XtW = X.T * w
        hess = XtW @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.pinv(hess) @ (XtW @ z)
        if np.max(np.abs(step - beta)) < 1e-8:
            beta = step
            converged = True
            break
        beta = step
    eta = X @ beta
    p = sigmoid(eta)
    w = np.clip(p * (1 - p), 1e-8, None)
    hess = (X.T * w) @ X + ridge * np.eye(X.shape[1])
    scores = X * (yv - p)[:, None]
    meat, n_groups = _cluster_meat(scores, groups)
    hess_inv = np.linalg.pinv(hess)
    cov = hess_inv @ meat @ hess_inv
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    return Fit(
        params=beta,
        se=se,
        n=len(yv),
        n_groups=n_groups,
        names=names,
        cov=cov,
        extra={"converged": converged, "loglik": float((yv * np.log(np.clip(p, 1e-12, 1)) + (1 - yv) * np.log(np.clip(1 - p, 1e-12, 1))).sum())},
    )


def smd(a: pd.Series, b: pd.Series) -> float:
    a = pd.to_numeric(a, errors="coerce").dropna()
    b = pd.to_numeric(b, errors="coerce").dropna()
    if len(a) < 2 or len(b) < 2:
        return np.nan
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2.0)
    if pooled == 0:
        return 0.0 if a.mean() == b.mean() else np.nan
    return float((a.mean() - b.mean()) / pooled)


def bootstrap_cluster_ci(
    frame: pd.DataFrame,
    statistic,
    group: str,
    n_boot: int,
    seed: int,
    alpha: float = 0.05,
) -> tuple[float, float, float, int]:
    """Percentile bootstrap that resamples clusters (groups) with replacement."""
    rng = np.random.default_rng(seed)
    groups = frame[group].dropna().unique()
    values = []
    for _ in range(n_boot):
        draw = rng.choice(groups, size=len(groups), replace=True)
        pieces = [frame[frame[group] == g] for g in draw]
        sample = pd.concat(pieces, ignore_index=True) if pieces else frame.iloc[0:0]
        try:
            values.append(float(statistic(sample)))
        except Exception:  # pragma: no cover - defensive for degenerate draws
            continue
    if len(values) < 10:
        return np.nan, np.nan, np.nan, len(values)
    values = np.asarray(values)
    return (
        float(np.mean(values)),
        float(np.quantile(values, alpha / 2)),
        float(np.quantile(values, 1 - alpha / 2)),
        len(values),
    )


def auc(y: np.ndarray, p: np.ndarray) -> float:
    from sklearn.metrics import roc_auc_score

    y = np.asarray(y)
    if len(np.unique(y)) < 2:
        return np.nan
    return float(roc_auc_score(y, p))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    from sklearn.metrics import brier_score_loss

    return float(brier_score_loss(y, p))


def rmse(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(p)) ** 2)))


def mae(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(p))))
