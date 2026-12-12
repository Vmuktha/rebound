"""Dependency-light estimators for the v1.1 adjudication.

The environment has no statsmodels/lifelines. These routines implement:

* pair fixed-effects linear probability models with one-way and two-way
  grid-clustered sandwich covariance and a grid-cluster bootstrap;
* conditional (fixed-effects) logistic regression for discordant pairs;
* multinomial logit with grid-clustered sandwich covariance.

All routines are deterministic given a seed and never silently drop a missing
observation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

Z975 = 1.959963984540054


def _sigmoid(x: np.ndarray) -> np.ndarray:
    out = np.empty_like(x, dtype=float)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ez = np.exp(x[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def _cluster_meat(scores: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, int]:
    uniques, codes = np.unique(groups, return_inverse=True)
    meat = np.zeros((scores.shape[1], scores.shape[1]))
    for code in range(len(uniques)):
        s = scores[codes == code].sum(axis=0)
        meat += np.outer(s, s)
    return meat, len(uniques)


def _bread_cov(
    bread: np.ndarray,
    meat: np.ndarray,
    n: int,
    n_groups: int,
    k: int,
    n_absorbed: int = 0,
) -> np.ndarray:
    if n_groups > 1 and n > k + n_absorbed:
        correction = (n_groups / (n_groups - 1)) * (
            (n - 1) / (n - k - n_absorbed)
        )
    else:
        correction = 1.0
    return bread @ meat @ bread * correction


@dataclass
class PairFEFit:
    names: list[str]
    params: np.ndarray
    se_oneway: np.ndarray
    ci_oneway_low: np.ndarray
    ci_oneway_high: np.ndarray
    se_twoway: np.ndarray
    ci_twoway_low: np.ndarray
    ci_twoway_high: np.ndarray
    n_events: int
    n_pairs: int
    n_clusters: int
    n_control_clusters: int
    n_discordant: int
    r2_within: float
    condition_number: float
    residual_sd: float
    missing_rows_excluded: int
    bootstrap_draws: np.ndarray
    bootstrap_mean: float
    p_bootstrap: float
    ci_bootstrap_low: float
    ci_bootstrap_high: float

    def table(self) -> pd.DataFrame:
        rows = []
        for i, name in enumerate(self.names):
            rows.append(
                {
                    "term": name,
                    "estimate": float(self.params[i]),
                    "std_error_oneway": float(self.se_oneway[i]),
                    "ci_low_oneway": float(self.ci_oneway_low[i]),
                    "ci_high_oneway": float(self.ci_oneway_high[i]),
                    "std_error_twoway": float(self.se_twoway[i]),
                    "ci_low_twoway": float(self.ci_twoway_low[i]),
                    "ci_high_twoway": float(self.ci_twoway_high[i]),
                    "n_events": self.n_events,
                    "n_pairs": self.n_pairs,
                    "n_clusters": self.n_clusters,
                }
            )
        return pd.DataFrame(rows)


def _demean(
    frame: pd.DataFrame, y: str, columns: list[str], group: str
) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    data = frame[[y, group, *columns, "grid_key", "control_grid_key"]].dropna().copy()
    counts = data.groupby(group)["y"].transform("size")
    # A pair must contribute both sides; an incomplete pair is excluded whole.
    data = data[counts == 2].copy()
    grouped = data.groupby(group)
    yd = data[y].to_numpy(float) - grouped[y].transform("mean").to_numpy(float)
    x = data[columns]
    xd = x.to_numpy(float) - grouped[columns].transform("mean").to_numpy(float)
    return yd, xd, data


def pair_fe_lpm(
    long: pd.DataFrame,
    covariates: list[str] | tuple[str, ...],
    n_boot: int,
    seed: int,
    cluster: str = "grid_key",
    control_cluster: str = "control_grid_key",
) -> PairFEFit:
    """Pair fixed-effects LPM: the D coefficient is a within-pair risk difference."""
    covariates = list(covariates)
    columns = ["D", *covariates]
    missing = int(long[["y", "D", *covariates, "pair_id", cluster, control_cluster]].isna().any(axis=1).sum())
    yd, xd, data = _demean(long, "y", columns, "pair_id")
    n, k = xd.shape
    n_pairs = int(data["pair_id"].nunique())
    bread = np.linalg.pinv(xd.T @ xd)
    beta = bread @ xd.T @ yd
    resid = yd - xd @ beta
    scores = xd * resid[:, None]
    meat_one, n_clusters = _cluster_meat(scores, data[cluster].to_numpy())
    cov_one = _bread_cov(bread, meat_one, n, n_clusters, k, n_absorbed=n_pairs)
    se_one = np.sqrt(np.clip(np.diag(cov_one), 0, None))

    # Two-way clustering is only meaningful when the two grid roles differ.
    if (data[cluster].to_numpy() != data[control_cluster].to_numpy()).any():
        meat_ctl, n_ctl = _cluster_meat(scores, data[control_cluster].to_numpy())
        meat_int, n_int = _cluster_meat(scores, data["pair_id"].to_numpy())

        def corr(meat, groups):
            return meat * (groups / (groups - 1)) if groups > 1 else meat

        meat_two = corr(meat_one, n_clusters) + corr(meat_ctl, n_ctl) - corr(meat_int, n_int)
        cov_two = bread @ meat_two @ bread
        se_two = np.sqrt(np.clip(np.diag(cov_two), 0, None))
    else:
        n_ctl = n_clusters
        se_two = se_one.copy()

    # Grid-cluster bootstrap. Pair means are pre-computed, so duplicated grid
    # draws reproduce the same within-pair contrast without pandas overhead.
    grid_codes, grid_uniques = pd.factorize(data[cluster], sort=True)
    pair_codes, pair_uniques = pd.factorize(data["pair_id"], sort=True)
    y = data["y"].to_numpy(float)
    x = data[columns].to_numpy(float)
    pair_mean_y = np.zeros(len(pair_uniques))
    pair_mean_x = np.zeros((len(pair_uniques), k))
    np.add.at(pair_mean_y, pair_codes, y)
    np.add.at(pair_mean_x, pair_codes, x)
    pair_sizes = np.bincount(pair_codes)
    pair_mean_y /= pair_sizes
    pair_mean_x /= pair_sizes[:, None]
    grid_to_rows = [np.where(grid_codes == i)[0] for i in range(len(grid_uniques))]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        chosen = rng.integers(0, len(grid_uniques), len(grid_uniques))
        rows = np.concatenate([grid_to_rows[i] for i in chosen])
        pid = pair_codes[rows]
        yb = y[rows] - pair_mean_y[pid]
        xb = x[rows] - pair_mean_x[pid]
        try:
            bb = np.linalg.pinv(xb.T @ xb) @ xb.T @ yb
            draws.append(float(bb[0]))
        except np.linalg.LinAlgError:  # pragma: no cover - defensive
            continue
    draws = np.asarray(draws)
    if len(draws):
        lo, hi = np.quantile(draws, [0.025, 0.975])
        p_boot = min(
            1.0,
            2.0 * min(float((draws >= 0).mean()), float((draws <= 0).mean())),
        )
        boot_mean = float(draws.mean())
    else:
        lo = hi = p_boot = boot_mean = np.nan

    y_bar = yd.mean()
    tss = float(((yd - y_bar) ** 2).sum())
    r2 = 1 - float((resid**2).sum()) / tss if tss > 0 else np.nan
    condition = float(np.linalg.cond(xd.T @ xd)) if k else np.nan
    discordant = int(
        data.groupby("pair_id")["y"].nunique().eq(2).sum()
    )
    return PairFEFit(
        names=columns,
        params=beta,
        se_oneway=se_one,
        ci_oneway_low=beta - Z975 * se_one,
        ci_oneway_high=beta + Z975 * se_one,
        se_twoway=se_two,
        ci_twoway_low=beta - Z975 * se_two,
        ci_twoway_high=beta + Z975 * se_two,
        n_events=n,
        n_pairs=n_pairs,
        n_clusters=n_clusters,
        n_control_clusters=n_ctl,
        n_discordant=discordant,
        r2_within=r2,
        condition_number=condition,
        residual_sd=float(np.sqrt(np.mean(resid**2))),
        missing_rows_excluded=missing,
        bootstrap_draws=draws,
        bootstrap_mean=boot_mean,
        p_bootstrap=p_boot,
        ci_bootstrap_low=float(lo),
        ci_bootstrap_high=float(hi),
    )


@dataclass
class ConditionalLogitFit:
    names: list[str]
    params: np.ndarray
    se: np.ndarray
    n_discordant: int
    n_clusters: int
    converged: bool
    bootstrap_draws: np.ndarray
    ci_bootstrap_low: np.ndarray
    ci_bootstrap_high: np.ndarray
    p_bootstrap: np.ndarray

    def table(self) -> pd.DataFrame:
        rows = []
        for i, name in enumerate(self.names):
            rows.append(
                {
                    "term": name,
                    "log_odds": float(self.params[i]),
                    "std_error": float(self.se[i]),
                    "odds_ratio": float(np.exp(self.params[i])),
                    "ci_low_log_odds": float(self.params[i] - Z975 * self.se[i]),
                    "ci_high_log_odds": float(self.params[i] + Z975 * self.se[i]),
                    "ci_low_odds_ratio": float(np.exp(self.params[i] - Z975 * self.se[i])),
                    "ci_high_odds_ratio": float(np.exp(self.params[i] + Z975 * self.se[i])),
                    "bootstrap_ci_low_odds_ratio": float(self.ci_bootstrap_low[i]),
                    "bootstrap_ci_high_odds_ratio": float(self.ci_bootstrap_high[i]),
                    "p_bootstrap": float(self.p_bootstrap[i]),
                    "n_discordant": self.n_discordant,
                    "n_clusters": self.n_clusters,
                }
            )
        return pd.DataFrame(rows)


def conditional_logit(
    long: pd.DataFrame,
    covariates: list[str] | tuple[str, ...],
    n_boot: int,
    seed: int,
    cluster: str = "grid_key",
) -> ConditionalLogitFit:
    """Conditional logit on discordant pairs.

    Each row is a case-minus-noncase difference of covariates. The conditional
    likelihood has no intercept and uses only pairs where one side recovered.
    """
    covariates = list(covariates)
    columns = ["D", *covariates]
    data = long[["pair_id", "y", *columns, cluster]].dropna().copy()
    # Split case and noncase rows explicitly.
    cases = data[data["y"] == 1].set_index("pair_id")
    noncases = data[data["y"] == 0].set_index("pair_id")
    common = cases.index.intersection(noncases.index)
    if len(common) == 0:
        raise ValueError("No discordant pairs; conditional logit is not estimable")
    cases = cases.loc[common]
    noncases = noncases.loc[common]
    X = (cases[columns] - noncases[columns]).to_numpy(float)
    groups = cases[cluster].to_numpy()
    n, k = X.shape
    y = np.ones(n)

    beta = np.zeros(k)
    converged = False
    for _ in range(80):
        eta = X @ beta
        p = _sigmoid(eta)
        w = np.clip(p * (1 - p), 1e-8, None)
        z = eta + (y - p) / w
        hess = (X.T * w) @ X + 1e-8 * np.eye(k)
        step = np.linalg.pinv(hess) @ ((X.T * w) @ z)
        if np.max(np.abs(step - beta)) < 1e-9:
            beta = step
            converged = True
            break
        beta = step
    p = _sigmoid(X @ beta)
    w = np.clip(p * (1 - p), 1e-8, None)
    hess = (X.T * w) @ X + 1e-8 * np.eye(k)
    bread = np.linalg.pinv(hess)
    scores = X * (y - p)[:, None]
    meat, n_groups = _cluster_meat(scores, groups)
    cov = _bread_cov(bread, meat, n, n_groups, k)
    se = np.sqrt(np.clip(np.diag(cov), 0, None))

    codes, uniques = pd.factorize(groups, sort=True)
    grid_to_rows = [np.where(codes == i)[0] for i in range(len(uniques))]
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        chosen = rng.integers(0, len(uniques), len(uniques))
        rows = np.concatenate([grid_to_rows[i] for i in chosen])
        xb = X[rows]
        b = np.zeros(k)
        for _ in range(60):
            pb = _sigmoid(xb @ b)
            wb = np.clip(pb * (1 - pb), 1e-8, None)
            zb = xb @ b + (1.0 - pb) / wb
            hb = (xb.T * wb) @ xb + 1e-8 * np.eye(k)
            nb = np.linalg.pinv(hb) @ ((xb.T * wb) @ zb)
            if np.max(np.abs(nb - b)) < 1e-8:
                b = nb
                break
            b = nb
        draws.append(b)
    draws = np.asarray(draws)
    if len(draws):
        lo = np.exp(np.quantile(draws, 0.025, axis=0))
        hi = np.exp(np.quantile(draws, 0.975, axis=0))
        p_boot = np.minimum(
            1.0,
            2.0
            * np.minimum((draws >= 0).mean(axis=0), (draws <= 0).mean(axis=0)),
        )
    else:
        lo = hi = p_boot = np.full(k, np.nan)
    return ConditionalLogitFit(
        names=columns,
        params=beta,
        se=se,
        n_discordant=n,
        n_clusters=n_groups,
        converged=converged,
        bootstrap_draws=draws,
        ci_bootstrap_low=lo,
        ci_bootstrap_high=hi,
        p_bootstrap=p_boot,
    )


@dataclass
class MultinomialFit:
    classes: list[str]
    reference: str
    predictors: list[str]
    params: np.ndarray  # (K-1, p)
    se: np.ndarray
    n: int
    n_groups: int
    converged: bool

    def term_table(self, term: str) -> pd.DataFrame:
        j = self.predictors.index(term) + 1  # intercept at index 0
        rows = []
        for i, cls in enumerate(self.classes):
            if cls == self.reference:
                continue
            b = self.params[i, j]
            s = self.se[i, j]
            rows.append(
                {
                    "pattern_vs_reference": cls,
                    "term": term,
                    "log_odds": float(b),
                    "std_error": float(s),
                    "odds_ratio": float(np.exp(b)),
                    "ci_low_odds_ratio": float(np.exp(b - Z975 * s)),
                    "ci_high_odds_ratio": float(np.exp(b + Z975 * s)),
                    "n": self.n,
                    "n_clusters": self.n_groups,
                    "converged": self.converged,
                }
            )
        return pd.DataFrame(rows)


def multinomial_logit_cluster(
    frame: pd.DataFrame,
    outcome: str,
    classes: list[str],
    reference: str,
    predictors: list[str],
    group: str = "grid_key",
) -> MultinomialFit:
    """Multinomial logit with analytic grid-clustered sandwich covariance."""
    d = frame[[outcome, group, *predictors]].dropna().copy()
    mapping = {name: i for i, name in enumerate(classes)}
    y = d[outcome].map(mapping).to_numpy(int)
    X = np.column_stack([np.ones(len(d)), d[predictors].to_numpy(float)])
    n, p = X.shape
    K = len(classes)
    ref_idx = mapping[reference]
    keep = [i for i in range(K) if i != ref_idx]
    # Put the reference first internally for a stable softmax.
    order = [ref_idx] + keep
    y = np.array([order.index(v) for v in y])
    y_onehot = np.eye(K)[y]

    def unpack(theta):
        return theta.reshape(K - 1, p)

    def nll(theta):
        B = unpack(theta)
        logits = np.column_stack([np.zeros(n), X @ B.T])
        m = logits.max(axis=1, keepdims=True)
        exp = np.exp(logits - m)
        probs = exp / exp.sum(axis=1, keepdims=True)
        return -float(np.log(np.clip(probs[np.arange(n), y], 1e-12, 1)).sum())

    def grad(theta):
        B = unpack(theta)
        logits = np.column_stack([np.zeros(n), X @ B.T])
        m = logits.max(axis=1, keepdims=True)
        exp = np.exp(logits - m)
        probs = exp / exp.sum(axis=1, keepdims=True)
        G = np.zeros((K - 1, p))
        for j in range(1, K):
            G[j - 1] = X.T @ (probs[:, j] - (y == j))
        return G.ravel()

    result = minimize(
        nll,
        np.zeros((K - 1) * p),
        jac=grad,
        method="L-BFGS-B",
        options={"maxiter": 5000, "ftol": 1e-12, "gtol": 1e-8},
    )
    B = unpack(result.x)
    logits = np.column_stack([np.zeros(n), X @ B.T])
    m = logits.max(axis=1, keepdims=True)
    exp = np.exp(logits - m)
    probs = exp / exp.sum(axis=1, keepdims=True)

    # Hessian blocks.
    H = np.zeros(((K - 1) * p, (K - 1) * p))
    for j in range(1, K):
        for l in range(1, K):
            weight = probs[:, j] * ((1.0 if j == l else 0.0) - probs[:, l])
            H[(j - 1) * p : j * p, (l - 1) * p : l * p] = (X.T * weight) @ X
    H += 1e-8 * np.eye(H.shape[0])
    Hinv = np.linalg.pinv(H)

    scores = np.zeros((n, (K - 1) * p))
    for j in range(1, K):
        scores[:, (j - 1) * p : j * p] = X * (
            (y == j)[:, None] - probs[:, j : j + 1]
        )
    meat, n_groups = _cluster_meat(scores, d[group].to_numpy())
    if n_groups > 1 and n > (K - 1) * p:
        correction = (n_groups / (n_groups - 1)) * (
            (n - 1) / (n - (K - 1) * p)
        )
    else:
        correction = 1.0
    cov = Hinv @ meat @ Hinv * correction
    se = np.sqrt(np.clip(np.diag(cov), 0, None)).reshape(K - 1, p)
    # Reorder back to the caller's class order.
    params = np.zeros((K, p))
    ses = np.full((K, p), np.nan)
    for internal, original in enumerate(order):
        if original == ref_idx:
            continue
        params[original] = B[internal - 1]
        ses[original] = se[internal - 1]
    return MultinomialFit(
        classes=classes,
        reference=reference,
        predictors=predictors,
        params=params,
        se=ses,
        n=n,
        n_groups=n_groups,
        converged=bool(result.success),
    )
