"""Stage 3 fragility modelling on the validated Layer 1 v2 outputs.

Reuses the established REBOUND Stage 3 formulations:

* grid feature aggregation and percentile normalization,
* silhouette-selected KMeans fragility regimes,
* random-forest NDVI x soil-moisture fragility surface and derivatives,
* AFRI = lambda_r * kappa_b * mean(RDI percentiles).

Two demonstrable implementation defects in the historical scripts are corrected:

1. The historical curvature predictor set included ``srri_pct`` while also
   predicting ``srri_pct`` (target leakage). The non-leaking predictor set is
   used here, as in the historical continuous-surface script.
2. Historical stability/curvature resampling used unseeded randomness. Every
   stochastic step here is seeded and recorded.

Grids without a defined in-window SRRI remain unknown (NaN) rather than being
labelled non-fragile. No missing data are imputed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from layer1_recovery.metrics import aggregate_srri

BASINS = ("godavari", "kaveri", "krishna", "narmada", "sabarmati", "mahanadi")
DIR_NAME = {"mahanadi": "mahanadi-pilot"}
COVERAGE = {
    "godavari": ("available-data", "All 1,384 available Layer 0 grids; not independently established complete geographic coverage."),
    "kaveri": ("available-data", "All 3,455 complete-case grids; 8 soil-moisture-incomplete grids excluded, not imputed."),
    "krishna": ("available-data", "All 2,508 available Layer 0 grids."),
    "narmada": ("available-data", "All 4,544 available Layer 0 grids."),
    "sabarmati": ("available-data", "All 1,631 available Layer 0 grids."),
    "mahanadi": ("limited-AOI pilot", "Limited-AOI pilot of 1,102 grids; NOT full-basin coverage."),
}

FEATURES = [
    "rdi_ndvi_pct",
    "rdi_lst_pct",
    "rdi_sm_pct",
    "failure_frequency_pct",
    "stress_frequency_pct",
    "true_recovery_duration_pct",
]
TARGET = "srri_pct"
CLUSTER_FEATURES = FEATURES
GRID_RES = 60
UPPER_PERCENTILE = 0.90
N_BOOT = 20
GRID_SIZE_BOOT = 25
SEED = 42


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_layer1(basin: str, root: Path) -> pd.DataFrame:
    basin_dir = root / DIR_NAME.get(basin, basin)
    path = basin_dir / "grid_month_recovery.csv"
    if not path.is_file():
        raise FileNotFoundError(f"Missing Layer 1 grid-month output: {path}")
    frame = pd.read_csv(path, low_memory=False)
    frame["date"] = pd.to_datetime(frame["date"])
    if frame.duplicated(["grid_id", "date"]).any():
        raise ValueError(f"{basin}: duplicate grid/date keys in Layer 1 output")
    # Map corrected soil-moisture names onto the established Stage 3 schema.
    renames = {
        "rdi_soil_moisture": "rdi_sm",
        "recovery_failure_soil_moisture": "recovery_failure_sm",
        "false_recovery_soil_moisture": "false_recovery_sm",
    }
    frame = frame.rename(columns={k: v for k, v in renames.items() if k in frame.columns})
    frame["basin"] = basin
    frame.sort_values(["grid_id", "date"], kind="mergesort", inplace=True)
    frame.reset_index(drop=True, inplace=True)
    return frame


def recovery_duration(group: pd.DataFrame) -> float:
    """Established true-recovery-duration episode logic.

    Operates on the full union calendar so absent months break continuity.
    """
    group = group.sort_values("date")
    durations: list[int] = []
    counting = False
    current = 0
    for _, row in group.iterrows():
        if row.get("stress_end", 0) == 1:
            counting = True
            current = 0
            continue
        if counting:
            if row.get("recovery_window", 0) == 1:
                current += 1
                if (
                    row.get("recovery_failure_ndvi", 0) == 1
                    or row.get("recovery_failure_lst", 0) == 1
                    or row.get("recovery_failure_sm", 0) == 1
                ):
                    durations.append(current)
                    counting = False
                    current = 0
            else:
                durations.append(current)
                counting = False
                current = 0
    return float(np.mean(durations)) if durations else 0.0


def grid_features(frame: pd.DataFrame, basin: str) -> pd.DataFrame:
    observed = frame.loc[frame["observation_available"] == 1].copy()
    observed["any_failure"] = (
        (observed["recovery_failure_ndvi"] == 1)
        | (observed["recovery_failure_lst"] == 1)
        | (observed["recovery_failure_sm"] == 1)
    ).astype(int)
    observed["srri"] = aggregate_srri(observed)
    durations = (
        frame.groupby("grid_id", sort=True)
        .apply(recovery_duration, include_groups=False)
        .rename("true_recovery_duration")
        .reset_index()
    )
    identity = (
        frame.groupby("grid_id", as_index=False)[["lat", "lon"]].first()
    )
    grid = (
        observed.groupby("grid_id")
        .agg(
            rdi_ndvi=("rdi_ndvi", "mean"),
            rdi_lst=("rdi_lst", "mean"),
            rdi_sm=("rdi_sm", "mean"),
            srri=("srri", "mean"),
            failure_frequency=("any_failure", "mean"),
            stress_frequency=("stress_state", "mean"),
        )
        .reset_index()
    )
    grid = grid.merge(durations, on="grid_id", how="left").merge(
        identity, on="grid_id", how="left"
    )
    grid["basin"] = basin
    grid["coverage"], grid["coverage_note"] = COVERAGE[basin]
    for column in [
        "rdi_ndvi",
        "rdi_lst",
        "rdi_sm",
        "srri",
        "failure_frequency",
        "stress_frequency",
        "true_recovery_duration",
    ]:
        grid[column + "_pct"] = grid[column].rank(pct=True)
    threshold = grid["srri_pct"].quantile(0.95)
    grid["extreme_fragility"] = np.where(
        grid["srri_pct"].isna(),
        np.nan,
        (grid["srri_pct"] >= threshold).astype(float),
    )
    grid["fragility_threshold_srri_pct"] = threshold
    return grid


def cluster_regimes(grid: pd.DataFrame, basin: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    usable = grid.dropna(subset=CLUSTER_FEATURES).copy()
    if len(usable) < 8:
        grid["cluster"] = -1
        return grid, pd.DataFrame(), {"basin": basin, "available": False, "reason": "fewer than 8 complete grid feature rows"}
    scaler = StandardScaler()
    scaled = scaler.fit_transform(usable[CLUSTER_FEATURES])
    best_k, best_score = None, -1.0
    candidates = []
    for k in range(2, 6):
        if len(usable) <= k:
            continue
        kmeans = KMeans(n_clusters=k, random_state=SEED, n_init=10)
        labels = kmeans.fit_predict(scaled)
        if len(set(labels)) < 2:
            continue
        score = float(silhouette_score(scaled, labels))
        candidates.append({"basin": basin, "k": k, "silhouette": score})
        if score > best_score:
            best_score, best_k = score, k
    if best_k is None:
        grid["cluster"] = -1
        return grid, pd.DataFrame(candidates), {"basin": basin, "available": False, "reason": "no valid clustering"}
    kmeans = KMeans(n_clusters=best_k, random_state=SEED, n_init=10)
    usable["cluster"] = kmeans.fit_predict(scaled)
    grid = grid.merge(
        usable[["grid_id", "cluster"]], on="grid_id", how="left"
    )
    grid["cluster"] = grid["cluster"].fillna(-1).astype(int)
    profile = (
        usable.groupby("cluster")
        .agg(
            n_grids=("grid_id", "size"),
            lat_mean=("lat", "mean"),
            lon_mean=("lon", "mean"),
            extreme_fragility_rate=("extreme_fragility", "mean"),
            srri_pct_mean=("srri_pct", "mean"),
            rdi_ndvi_pct_mean=("rdi_ndvi_pct", "mean"),
            rdi_lst_pct_mean=("rdi_lst_pct", "mean"),
            rdi_sm_pct_mean=("rdi_sm_pct", "mean"),
            failure_frequency_pct_mean=("failure_frequency_pct", "mean"),
            stress_frequency_pct_mean=("stress_frequency_pct", "mean"),
            true_recovery_duration_pct_mean=("true_recovery_duration_pct", "mean"),
        )
        .reset_index()
    )
    profile.insert(0, "basin", basin)
    return grid, pd.DataFrame(candidates), {
        "basin": basin,
        "available": True,
        "best_k": int(best_k),
        "best_silhouette": float(best_score),
    }


def surface_and_curvature(
    grid: pd.DataFrame,
    *,
    seed: int,
    n_estimators: int = 400,
    max_depth: int = 8,
    grid_res: int = GRID_RES,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float, int]:
    usable = grid.dropna(subset=FEATURES + [TARGET]).copy()
    if len(usable) < 20:
        raise ValueError("Insufficient complete grid rows for curvature modelling")
    X = usable[FEATURES]
    y = usable[TARGET]
    if TARGET in FEATURES:
        raise ValueError("Target leakage: target appears in predictors")
    model = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=seed,
        n_jobs=1,
    )
    model.fit(X, y)
    base = X.mean().to_dict()
    axis = np.linspace(0.0, 1.0, grid_res)
    rows = []
    for ndvi in axis:
        for sm in axis:
            row = dict(base)
            row["rdi_ndvi_pct"] = ndvi
            row["rdi_sm_pct"] = sm
            rows.append(row)
    predictions = model.predict(pd.DataFrame(rows))
    surface = predictions.reshape(grid_res, grid_res)
    dx = np.gradient(surface, axis=0)
    dy = np.gradient(surface, axis=1)
    dxx = np.gradient(dx, axis=0)
    dyy = np.gradient(dy, axis=1)
    dxy = np.gradient(dx, axis=1)
    idx = int(UPPER_PERCENTILE * grid_res)
    curvature = float(np.max(np.abs(dxx[idx:, idx:])) + np.max(np.abs(dyy[idx:, idx:])))
    interaction = float(np.max(np.abs(dxy[idx:, idx:])))
    return axis, surface, model, curvature, interaction, int(len(usable))


def bootstrap_curvature(grid: pd.DataFrame, *, seed: int, boot: int = N_BOOT, grid_res: int = GRID_SIZE_BOOT) -> dict:
    usable = grid.dropna(subset=FEATURES + [TARGET]).copy()
    if len(usable) < 20:
        return {"mean_curvature": float("nan"), "std_curvature": float("nan"), "cv": float("nan"), "boot": 0}
    rng = np.random.default_rng(seed)
    values = []
    axis = np.linspace(0.0, 1.0, grid_res)
    for _ in range(boot):
        sample = usable.sample(
            n=len(usable), replace=True, random_state=int(rng.integers(0, 2**31 - 1))
        )
        X = sample[FEATURES]
        y = sample[TARGET]
        model = RandomForestRegressor(
            n_estimators=150, max_depth=8, random_state=seed, n_jobs=1
        )
        model.fit(X, y)
        base = X.mean().to_dict()
        rows = []
        for ndvi in axis:
            for sm in axis:
                row = dict(base)
                row["rdi_ndvi_pct"] = ndvi
                row["rdi_sm_pct"] = sm
                rows.append(row)
        surface = model.predict(pd.DataFrame(rows)).reshape(grid_res, grid_res)
        dx = np.gradient(surface, axis=0)
        dy = np.gradient(surface, axis=1)
        dxx = np.gradient(dx, axis=0)
        dyy = np.gradient(dy, axis=1)
        values.append(float(np.max(np.abs(dxx)) + np.max(np.abs(dyy))))
    values = np.asarray(values)
    mean = float(values.mean())
    std = float(values.std())
    return {
        "mean_curvature": mean,
        "std_curvature": std,
        "cv": float(std / (mean + 1e-12)),
        "boot": int(len(values)),
    }


def afri(grid: pd.DataFrame, curvature: float) -> pd.DataFrame:
    frame = grid.copy()
    cluster_prob = (
        frame.dropna(subset=["extreme_fragility"])
        .groupby("cluster")["extreme_fragility"]
        .mean()
        .to_dict()
    )
    frame["lambda_r"] = frame["cluster"].map(cluster_prob)
    component = (
        frame["rdi_ndvi_pct"] + frame["rdi_lst_pct"] + frame["rdi_sm_pct"]
    ) / 3.0
    frame["afri"] = frame["lambda_r"] * float(curvature) * component
    return frame


def afri_sensitivity(grid: pd.DataFrame, curvature: float) -> pd.DataFrame:
    """Recompute AFRI under alternative cluster counts using the same formula."""
    usable = grid.dropna(subset=CLUSTER_FEATURES + ["extreme_fragility"]).copy()
    scaler = StandardScaler()
    scaled = scaler.fit_transform(usable[CLUSTER_FEATURES])
    rows = []
    primary = grid.set_index("grid_id")["afri"]
    for k in range(2, 6):
        if len(usable) <= k:
            continue
        labels = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit_predict(scaled)
        temp = grid.copy()
        temp["alt_cluster"] = -1
        temp.loc[usable.index, "alt_cluster"] = labels
        probs = (
            temp.dropna(subset=["extreme_fragility"])
            .groupby("alt_cluster")["extreme_fragility"]
            .mean()
            .to_dict()
        )
        temp["alt_lambda"] = temp["alt_cluster"].map(probs)
        component = (
            temp["rdi_ndvi_pct"] + temp["rdi_lst_pct"] + temp["rdi_sm_pct"]
        ) / 3.0
        alt = temp["alt_lambda"] * float(curvature) * component
        temp["alt_afri"] = alt
        joined = pd.DataFrame(
            {"primary": primary, "alt": temp.set_index("grid_id")["alt_afri"]}
        ).dropna()
        corr = float(joined["primary"].corr(joined["alt"], method="spearman")) if len(joined) > 2 else float("nan")
        rows.append(
            {
                "scenario": f"cluster_k={k}",
                "k": k,
                "n_grids": int(len(joined)),
                "spearman_vs_primary": corr,
            }
        )
    return pd.DataFrame(rows)


def plot_surface(axis: np.ndarray, surface: np.ndarray, basin: str, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    image = ax.imshow(
        surface,
        origin="lower",
        aspect="auto",
        extent=[axis[0], axis[-1], axis[0], axis[-1]],
        cmap="inferno",
    )
    ax.set_xlabel("NDVI RDI percentile (adverse direction)")
    ax.set_ylabel("Soil-moisture RDI percentile (adverse direction)")
    ax.set_title(f"{basin}: predicted SRRI fragility surface")
    fig.colorbar(image, ax=ax, label="Predicted SRRI percentile")
    fig.tight_layout()
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_spatial(grid: pd.DataFrame, basin: str, out: Path) -> None:
    frame = grid.dropna(subset=["lat", "lon", "afri"])
    if frame.empty:
        return
    if len(frame) > 6000:
        frame = frame.sample(6000, random_state=SEED)
    fig, ax = plt.subplots(figsize=(6.6, 5.4))
    scatter = ax.scatter(
        frame["lon"], frame["lat"], c=frame["afri"], s=8, cmap="viridis", alpha=0.8
    )
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(f"{basin}: grid AFRI spatial distribution")
    fig.colorbar(scatter, ax=ax, label="AFRI")
    fig.tight_layout()
    fig.savefig(out, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_bars(summary: pd.DataFrame, column: str, ylabel: str, title: str, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = [
        "#b5651d" if scope == "limited-AOI pilot" else "#2e6f95"
        for scope in summary["coverage"]
    ]
    ax.bar(summary["basin"], summary[column], color=colors)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=20)
    text = "Mahanadi is a limited-AOI pilot, not full-basin coverage."
    ax.text(0.5, -0.22, text, transform=ax.transAxes, ha="center", va="top", fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=170, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--layer1-root", default="results/corrected/layer1-v2-final")
    parser.add_argument("--output-dir", default="results/corrected/stage3-v2-final")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    layer1_root = Path(args.layer1_root)
    output = Path(args.output_dir)
    if output.exists() and (output / "stage3_manifest.json").exists():
        raise FileExistsError(f"Refusing to overwrite completed Stage 3 run: {output}")
    output.mkdir(parents=True, exist_ok=True)

    started = datetime.now(timezone.utc)
    all_grid: list[pd.DataFrame] = []
    cluster_rows: list[pd.DataFrame] = []
    candidate_rows: list[pd.DataFrame] = []
    curvature_rows: list[dict] = []
    bootstrap_rows: list[dict] = []
    sensitivity_rows: list[pd.DataFrame] = []
    basin_rows: list[dict] = []
    input_hashes: dict[str, dict] = {}

    for basin in BASINS:
        print(f"[stage3] {basin}")
        basin_dir = layer1_root / DIR_NAME.get(basin, basin)
        input_hashes[basin] = {
            "grid_month_recovery": sha256(basin_dir / "grid_month_recovery.csv"),
            "run_manifest": sha256(basin_dir / "run_manifest.json"),
        }
        frame = load_layer1(basin, layer1_root)
        grid = grid_features(frame, basin)
        grid, candidates, cluster_info = cluster_regimes(grid, basin)
        cluster_rows.append(grid[["basin", "grid_id", "cluster"]])
        if not candidates.empty:
            candidate_rows.append(candidates)
        axis, surface, model, curvature, interaction, n_usable = surface_and_curvature(
            grid, seed=args.seed
        )
        grid = afri(grid, curvature)
        grid["curvature_strength"] = curvature
        grid["interaction_strength"] = interaction
        sensitivity = afri_sensitivity(grid, curvature)
        sensitivity.insert(0, "basin", basin)
        sensitivity_rows.append(sensitivity)
        boot = bootstrap_curvature(grid, seed=args.seed)
        bootstrap_rows.append({"basin": basin, **boot})
        curvature_rows.append(
            {
                "basin": basin,
                "curvature_strength": curvature,
                "interaction_strength": interaction,
                "n_grids_modelled": n_usable,
                "surface_grid_res": GRID_RES,
                "model": "RandomForestRegressor",
                "n_estimators": 400,
                "max_depth": 8,
                "seed": args.seed,
                "target": TARGET,
                "features": ";".join(FEATURES),
            }
        )
        # Persist surface and cluster artefacts per basin.
        pd.DataFrame(surface).to_csv(output / f"fragility_surface_{basin}.csv", index=False)
        grid[grid["cluster"] >= 0][
            ["basin", "grid_id", "cluster"] + CLUSTER_FEATURES + ["extreme_fragility"]
        ].to_csv(output / f"clusters_{basin}.csv", index=False)
        plot_surface(axis, surface, basin, output / f"fig_surface_{basin}.png")
        plot_spatial(grid, basin, output / f"fig_spatial_afri_{basin}.png")

        complete = grid.dropna(subset=["extreme_fragility"])
        basin_rows.append(
            {
                "basin": basin,
                "coverage": COVERAGE[basin][0],
                "coverage_note": COVERAGE[basin][1],
                "grids": int(len(grid)),
                "grids_complete_features": int(len(complete)),
                "grids_unknown_srri": int(grid["srri"].isna().sum()),
                "clusters": int(cluster_info.get("best_k", 0)) if cluster_info.get("available") else 0,
                "silhouette": cluster_info.get("best_silhouette"),
                "curvature_strength": curvature,
                "interaction_strength": interaction,
                "extreme_fragility_rate": float(complete["extreme_fragility"].mean()) if len(complete) else float("nan"),
                "afri_mean": float(grid["afri"].mean()),
                "afri_std": float(grid["afri"].std()),
                "srri_in_window_mean": float(grid["srri"].mean()),
                "curvature_bootstrap_cv": boot["cv"],
                "curvature_bootstrap_mean": boot["mean_curvature"],
            }
        )
        all_grid.append(
            grid[
                [
                    "basin",
                    "grid_id",
                    "lat",
                    "lon",
                    "coverage",
                    "coverage_note",
                    "rdi_ndvi",
                    "rdi_lst",
                    "rdi_sm",
                    "srri",
                    "failure_frequency",
                    "stress_frequency",
                    "true_recovery_duration",
                    "rdi_ndvi_pct",
                    "rdi_lst_pct",
                    "rdi_sm_pct",
                    "srri_pct",
                    "failure_frequency_pct",
                    "stress_frequency_pct",
                    "true_recovery_duration_pct",
                    "extreme_fragility",
                    "fragility_threshold_srri_pct",
                    "cluster",
                    "lambda_r",
                    "afri",
                    "curvature_strength",
                    "interaction_strength",
                ]
            ]
        )

    grid_features_all = pd.concat(all_grid, ignore_index=True)
    grid_features_all.sort_values(["basin", "grid_id"], inplace=True)
    grid_features_all.reset_index(drop=True, inplace=True)
    grid_features_all.to_csv(output / "stage3_grid_features.csv", index=False)
    pd.concat(cluster_rows, ignore_index=True).to_csv(output / "cluster_labels.csv", index=False)
    pd.concat(candidate_rows, ignore_index=True).to_csv(output / "cluster_selection.csv", index=False)
    pd.concat(sensitivity_rows, ignore_index=True).to_csv(output / "afri_sensitivity.csv", index=False)
    pd.DataFrame(bootstrap_rows).to_csv(output / "curvature_bootstrap.csv", index=False)
    pd.DataFrame(curvature_rows).to_csv(output / "curvature_metrics.csv", index=False)
    basin_summary = pd.DataFrame(basin_rows)
    basin_summary.to_csv(output / "stage3_basin_summary.csv", index=False)
    grid_features_all.to_csv(output / "afri_per_basin.csv", index=False)

    plot_bars(basin_summary, "afri_mean", "Mean AFRI", "AFRI by basin (Layer 1 v2)", output / "fig_afri_by_basin.png")
    plot_bars(basin_summary, "extreme_fragility_rate", "Extreme fragility rate", "Extreme fragility by basin", output / "fig_extreme_fragility_rate.png")
    plot_bars(basin_summary, "curvature_strength", "Curvature strength", "Fragility-surface curvature by basin", output / "fig_curvature_by_basin.png")

    fig, ax = plt.subplots(figsize=(7, 5))
    frame = grid_features_all.dropna(subset=["afri", "srri_pct"])
    ax.scatter(frame["srri_pct"], frame["afri"], s=6, alpha=0.35, color="#2e6f95")
    ax.set_xlabel("Grid SRRI percentile")
    ax.set_ylabel("AFRI")
    ax.set_title("AFRI and SRRI association (descriptive)")
    fig.tight_layout()
    fig.savefig(output / "fig_afri_vs_srri.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    manifest = {
        "task": "stage3-v2-final",
        "status": "completed-stage3",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "runtime_seconds": float((datetime.now(timezone.utc) - started).total_seconds()),
        "seed": args.seed,
        "layer1_root": str(layer1_root),
        "inputs": input_hashes,
        "source_sha256": {
            relative: sha256(Path(relative))
            for relative in [
                "scripts/run_stage3_v2_final.py",
                "layer1_recovery/metrics.py",
                "rebound/corrected/afri.py",
                "rebound/corrected/curvature.py",
            ]
        },
        "parameters": {
            "features": FEATURES,
            "target": TARGET,
            "cluster_features": CLUSTER_FEATURES,
            "grid_res": GRID_RES,
            "upper_percentile": UPPER_PERCENTILE,
            "model": "RandomForestRegressor(n_estimators=400,max_depth=8)",
            "bootstrap": {"n_boot": N_BOOT, "grid_size": GRID_SIZE_BOOT, "n_estimators": 150},
            "percentile_normalization": "within-basin rank(pct=True)",
            "extreme_fragility": "srri_pct >= within-basin 95th percentile; unknown SRRI stays NaN",
        },
        "software": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
        },
        "outputs": {},
        "coverage": {basin: COVERAGE[basin][0] for basin in BASINS},
        "limitations": [
            "Mahanadi is a limited-AOI pilot, not full-basin coverage.",
            "Kaveri excludes 8 soil-moisture-incomplete grids (not imputed).",
            "AFRI uses cluster-level extreme-fragility incidence, so its association with extreme_fragility is descriptive, not independent validation.",
            "Grids without in-window SRRI remain NaN and are excluded from AFRI modelling rather than labelled non-fragile.",
        ],
    }
    for path in sorted(output.iterdir()):
        if path.is_file() and path.name != "stage3_manifest.json":
            manifest["outputs"][path.name] = sha256(path)
    manifest_path = output / "stage3_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "completed", "grids": int(len(grid_features_all)), "basins": len(BASINS)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
