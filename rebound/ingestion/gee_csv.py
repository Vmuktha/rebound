"""Non-destructive inspection and ingestion of REBOUND GEE grid CSV exports."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd


CHUNK_ROWS = 100_000
INDICATOR_FILENAME_TOKENS = {
    "rainfall": "monthly_chirps_grid",
    "ndvi": "monthly_ndvi_grid",
    "lst": "monthly_lst_grid",
    "soil_moisture": "monthly_soil_moisture_grid",
}
INDICATORS = tuple(INDICATOR_FILENAME_TOKENS)
COMMON_COLUMNS = ("system:index", "date", "mean", ".geo")


class SchemaError(ValueError):
    """Raised when a raw export does not satisfy the recorded GEE contract."""


@dataclass
class QualitySummary:
    source_path: str
    basin: str
    indicator: str
    size_bytes: int
    sha256: str
    columns: list[str]
    sampled_dtypes: dict[str, str]
    rows: int
    date_min: str | None
    date_max: str | None
    distinct_dates: int
    temporal_resolution: str | None
    raw_grid_ids: int
    coordinate_grid_ids: int
    duplicate_grid_date_records: int
    missing_values: dict[str, int]
    invalid_dates: int
    invalid_geometries: int
    coordinate_bounds: dict[str, float | None]
    mean_indicator_mismatches: int
    source_representation: str


def sha256_file(path: Path, block_size: int = 1_048_576) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(block_size):
            digest.update(block)
    return digest.hexdigest()


def infer_basin_indicator(path: Path) -> tuple[str, str]:
    basin = path.parent.name.lower()
    name = path.stem.lower()
    matches = [
        indicator for indicator, token in INDICATOR_FILENAME_TOKENS.items() if token in name
    ]
    if len(matches) != 1:
        raise SchemaError(f"Cannot infer one known indicator from filename: {path.name}")
    return basin, matches[0]


def validate_headers(columns: list[str], indicator: str) -> None:
    required = set(COMMON_COLUMNS) | {indicator}
    missing = sorted(required - set(columns))
    if missing:
        raise SchemaError(f"Missing required raw columns for {indicator}: {', '.join(missing)}")


def historical_geometry_reference(value: object) -> tuple[float, float] | None:
    """Return the historical preprocessor's GEE geometry reference coordinate.

    For polygons this is the arithmetic mean of every coordinate in the first
    ring, including the closing coordinate. It is intentionally *not* replaced
    with a geospatial centroid because the imported historical preprocessor
    used this exact calculation.
    """
    if not isinstance(value, str) or not value:
        return None
    try:
        geometry = json.loads(value)
        if geometry["type"] == "Point":
            lon, lat = geometry["coordinates"]
            return float(lat), float(lon)
        if geometry["type"] == "Polygon":
            ring = geometry["coordinates"][0]
            lons, lats = zip(*ring)
            return float(np.mean(lats)), float(np.mean(lons))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None
    return None


def coordinate_grid_id(lat: float, lon: float) -> str:
    """Canonical grid identity: polygon-centroid coordinates rounded to 8 decimals."""
    return f"{lat:.8f}_{lon:.8f}"


def _temporal_resolution(dates: set[pd.Timestamp]) -> str | None:
    if len(dates) < 2:
        return None
    ordered = sorted(dates)
    differences = [(right.year - left.year) * 12 + right.month - left.month for left, right in zip(ordered, ordered[1:])]
    if differences and set(differences) == {1}:
        return "monthly"
    return "irregular"


def inspect_raw_csv(path: Path, *, chunksize: int = CHUNK_ROWS) -> QualitySummary:
    """Inspect a large raw CSV incrementally, including exact grid/date duplicates."""
    basin, indicator = infer_basin_indicator(path)
    sample = pd.read_csv(path, nrows=1_000)
    columns = list(sample.columns)
    validate_headers(columns, indicator)
    usecols = list(COMMON_COLUMNS) + [indicator]
    missing = Counter({column: 0 for column in usecols})
    dates: set[pd.Timestamp] = set()
    rows = invalid_dates = invalid_geometries = mean_indicator_mismatches = 0
    raw_grid_ids: set[str] = set()
    lat_min = lon_min = float("inf")
    lat_max = lon_max = float("-inf")

    with tempfile.TemporaryDirectory(prefix="rebound-ingestion-") as directory:
        database = sqlite3.connect(Path(directory) / "seen.sqlite")
        database.execute("CREATE TABLE seen (grid_id TEXT NOT NULL, date TEXT NOT NULL, PRIMARY KEY (grid_id, date))")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize):
            rows += len(chunk)
            missing.update(chunk.isna().sum().astype(int).to_dict())
            parsed_dates = pd.to_datetime(chunk["date"], errors="coerce")
            invalid_dates += int(parsed_dates.isna().sum())
            dates.update(parsed_dates.dropna().dt.normalize().tolist())
            raw_grid_ids.update(chunk["system:index"].dropna().astype(str))
            numeric_mean = pd.to_numeric(chunk["mean"], errors="coerce")
            numeric_indicator = pd.to_numeric(chunk[indicator], errors="coerce")
            comparable = numeric_mean.notna() & numeric_indicator.notna()
            mean_indicator_mismatches += int((np.abs(numeric_mean[comparable] - numeric_indicator[comparable]) > 1e-12).sum())
            coordinates = chunk[".geo"].map(historical_geometry_reference)
            invalid_geometries += int(coordinates.isna().sum())
            keys: list[tuple[str, str]] = []
            for coordinate, date in zip(coordinates, parsed_dates):
                if coordinate is None or pd.isna(date):
                    continue
                lat, lon = coordinate
                lat_min, lat_max = min(lat_min, lat), max(lat_max, lat)
                lon_min, lon_max = min(lon_min, lon), max(lon_max, lon)
                keys.append((coordinate_grid_id(lat, lon), date.strftime("%Y-%m-%d")))
            database.executemany("INSERT OR IGNORE INTO seen VALUES (?, ?)", keys)
        unique_grid_dates = database.execute("SELECT COUNT(*) FROM seen").fetchone()[0]
        coordinate_grid_ids = database.execute("SELECT COUNT(DISTINCT grid_id) FROM seen").fetchone()[0]
        database.close()

    bounds = {
        "lat_min": None if lat_min == float("inf") else lat_min,
        "lat_max": None if lat_max == float("-inf") else lat_max,
        "lon_min": None if lon_min == float("inf") else lon_min,
        "lon_max": None if lon_max == float("-inf") else lon_max,
    }
    return QualitySummary(
        source_path=str(path), basin=basin, indicator=indicator, size_bytes=path.stat().st_size,
        sha256=sha256_file(path), columns=columns,
        sampled_dtypes={name: str(dtype) for name, dtype in sample.dtypes.items()}, rows=rows,
        date_min=min(dates).strftime("%Y-%m-%d") if dates else None,
        date_max=max(dates).strftime("%Y-%m-%d") if dates else None,
        distinct_dates=len(dates), temporal_resolution=_temporal_resolution(dates),
        raw_grid_ids=len(raw_grid_ids), coordinate_grid_ids=coordinate_grid_ids,
        duplicate_grid_date_records=rows - unique_grid_dates, missing_values=dict(missing),
        invalid_dates=invalid_dates, invalid_geometries=invalid_geometries,
        coordinate_bounds=bounds, mean_indicator_mismatches=mean_indicator_mismatches,
        source_representation="monthly GEE polygon-grid export with per-polygon mean values",
    )


def inventory_raw_root(raw_root: Path, *, chunksize: int = CHUNK_ROWS) -> dict[str, object]:
    files = sorted(raw_root.glob("*/*.csv"))
    if not files:
        raise FileNotFoundError(f"No raw CSV files found under {raw_root}")
    return {"raw_root": str(raw_root), "files": [asdict(inspect_raw_csv(path, chunksize=chunksize)) for path in files]}


def ingest_raw_csv(
    path: Path,
    *,
    output_path: Path,
    chunksize: int = CHUNK_ROWS,
) -> dict[str, object]:
    """Create a canonical, legacy-compatible projection without changing source data.

    Output preserves the historical preprocessor's `date`, `lat`, `lon`, and
    indicator value based on `mean`, and adds only a canonical `grid_id`.
    """
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite output: {output_path}")
    basin, indicator = infer_basin_indicator(path)
    sample = pd.read_csv(path, nrows=1_000)
    validate_headers(list(sample.columns), indicator)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    usecols = list(COMMON_COLUMNS) + [indicator]
    written = invalid_geometries = invalid_dates = 0
    header = True
    for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize):
        parsed_dates = pd.to_datetime(chunk["date"], errors="coerce")
        coordinates = chunk[".geo"].map(historical_geometry_reference)
        valid = parsed_dates.notna() & coordinates.notna()
        invalid_dates += int(parsed_dates.isna().sum())
        invalid_geometries += int(coordinates.isna().sum())
        if not valid.any():
            continue
        selected = chunk.loc[valid].copy()
        selected["date"] = parsed_dates.loc[valid].dt.strftime("%Y-%m-%d")
        selected["lat"] = coordinates.loc[valid].map(lambda item: item[0])
        selected["lon"] = coordinates.loc[valid].map(lambda item: item[1])
        selected["grid_id"] = [coordinate_grid_id(lat, lon) for lat, lon in zip(selected["lat"], selected["lon"])]
        # The historic script drops a duplicate indicator field and renames mean.
        selected[indicator] = pd.to_numeric(selected["mean"], errors="coerce")
        selected = selected[["date", "lat", "lon", "grid_id", indicator]]
        selected.to_csv(output_path, mode="w" if header else "a", header=header, index=False)
        header = False
        written += len(selected)
    if header:
        raise SchemaError("No valid rows were available for ingestion")
    return {
        "source_path": str(path), "source_sha256": sha256_file(path), "basin": basin,
        "indicator": indicator, "rows_written": written, "invalid_dates": invalid_dates,
        "invalid_geometries": invalid_geometries, "output_path": str(output_path),
        "output_sha256": sha256_file(output_path),
        "legacy_projection_columns": ["date", "lat", "lon", indicator],
        "additional_canonical_column": "grid_id",
    }
