"""Canonical Layer 1 recovery, RDI, failure and SRRI pipeline.
The runner composes the existing recovery-reference, debt and failure modules.
It adds only the orchestration needed for calendar-aligned, event-aware output:
complete monthly grids, stress-event identity, resilience gates around the
six-month window, and an auditable manifest.
Every operational choice not fixed by the manuscript is read from the supplied
configuration and recorded in the manifest. Historical scripts and outputs are
never read or overwritten.
"""
from __future__ import annotations
import json
import platform
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from layer1_recovery.debt.recovery_debt_index import compute_recovery_debt
from layer1_recovery.failure.recovery_failure_detection import run_recovery_failure_detection
from layer1_recovery.metrics import aggregate_srri
from layer1_recovery.rrm.recovery_reference_model import compute_recovery_baseline
from rebound.ingestion.gee_csv import sha256_file
LAYER0_COLUMNS = (
    "basin",
    "date",
    "lat",
    "lon",
    "grid_id",
    "ndvi",
    "lst",
    "soil_moisture",
    "stress_state",
    "stress_start",
    "stress_end",
    "recovery_window",
)
DEFAULT_INDICATORS = ("ndvi", "lst", "soil_moisture")
EVENT_FLAG_COLUMNS = ("stress_start", "stress_end", "recovery_window")
EVENT_SUMMARY_COLUMNS = (
    "basin",
    "grid_id",
    "indicator",
    "event_id",
    "stress_start_date",
    "stress_end_date",
    "recovery_window_start",
    "recovery_window_end",
    "recovery_window_months",
    "recovery_achieved",
    "delayed_recovery_failure",
    "false_recovery",
    "persistent_degradation",
    "recovery_failure",
    "max_rdi",
    "event_status",
    "event_assessable",
    "has_stress_end",
    "has_recovery_window",
    "recovery_window_complete",
    "has_post_window_followup",
    "delayed_recovery_assessable",
    "false_recovery_assessable",
    "persistent_degradation_assessable",
    "recovery_failure_assessable",
    "delayed_recovery_failure_assessed",
    "false_recovery_assessed",
    "persistent_degradation_assessed",
    "recovery_failure_assessed",
)
class Layer1ContractError(ValueError):
    """Raised for a Layer 0/Layer 1 contract violation before output."""
def load_config(path: Path) -> dict[str, object]:
    config = json.loads(path.read_text(encoding="utf-8"))
    required = {"run_id", "layer0_root", "layer0_manifests", "indicators", "parameters"}
    missing = sorted(required - set(config))
    if missing:
        raise Layer1ContractError(f"Layer 1 config missing keys: {', '.join(missing)}")
    return config


VALID_RDI_DIRECTIONS = {"lower_is_stress", "higher_is_stress", "symmetric"}


def _resolve_direction_map(
    config: dict[str, object], indicators: tuple[str, ...]
) -> dict[str, str]:
    """Return a validated per-indicator adverse-direction map.

    v2 configurations must declare ``rdi_direction_map`` explicitly. The
    historical v1 configuration predates the map; when its declared scientific
    choice is symmetric, synthesize an equivalent all-symmetric map so the v1
    evidence track remains runnable without changing its saved config hash.
    """
    raw = config.get("rdi_direction_map")
    if raw is None:
        declared = str(
            config.get("scientific_choices", {})
            .get("rdi_input_and_direction", "")
        ).lower()
        if "symmetric" in declared and "one-sided" not in declared:
            return {indicator: "symmetric" for indicator in indicators}
        raise Layer1ContractError(
            "Layer 1 config must declare rdi_direction_map for every indicator"
        )
    if not isinstance(raw, dict):
        raise Layer1ContractError("rdi_direction_map must be a mapping")
    missing = [indicator for indicator in indicators if indicator not in raw]
    if missing:
        raise Layer1ContractError(
            "rdi_direction_map missing indicators: " + ", ".join(missing)
        )
    extra = sorted(set(raw) - set(indicators))
    if extra:
        raise Layer1ContractError(
            "rdi_direction_map contains unknown indicators: " + ", ".join(extra)
        )
    resolved: dict[str, str] = {}
    for indicator in indicators:
        direction = str(raw[indicator])
        if direction not in VALID_RDI_DIRECTIONS:
            raise Layer1ContractError(
                f"Unknown rdi_direction_map value for {indicator}: {direction!r}"
            )
        resolved[indicator] = direction
    return resolved
def _resolve_config_path(config_path: Path, value: str) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    return config_path.parent.parent / path
def _layer0_input(
    config: dict[str, object], config_path: Path, basin: str
) -> tuple[Path, Path, dict[str, object], dict[str, object]]:
    manifests = config["layer0_manifests"]
    if not isinstance(manifests, dict) or basin not in manifests:
        raise Layer1ContractError(f"No Layer 0 manifest configured for basin: {basin}")
    root = _resolve_config_path(config_path, str(config["layer0_root"]))
    manifest_path = root / str(manifests[basin])
    if not manifest_path.is_file():
        raise Layer1ContractError(f"Layer 0 manifest missing: {manifest_path}")
    record = json.loads(manifest_path.read_text(encoding="utf-8"))
    if record.get("status") != "partial-success-layer0-only":
        raise Layer1ContractError(
            f"Layer 0 manifest is not a completed Layer 0 run: {manifest_path}"
        )
    basin_records = [item for item in record.get("basins", []) if item.get("basin") == basin]
    if len(basin_records) != 1:
        raise Layer1ContractError(
            f"Layer 0 manifest must contain exactly one record for {basin}"
        )
    basin_record = basin_records[0]
    events_path = manifest_path.parent / str(basin_record["events_path"])
    if not events_path.is_file():
        raise Layer1ContractError(f"Layer 0 event file missing: {events_path}")
    return events_path, manifest_path, record, basin_record
def read_layer0_events(path: Path, basin: str) -> pd.DataFrame:
    frame = pd.read_csv(path, usecols=list(LAYER0_COLUMNS), parse_dates=["date"])
    missing = sorted(set(LAYER0_COLUMNS) - set(frame.columns))
    if missing:
        raise Layer1ContractError(f"Layer 0 events missing columns: {', '.join(missing)}")
    if frame.empty:
        raise Layer1ContractError(f"Layer 0 events are empty: {path}")
    if frame["basin"].astype(str).str.lower().nunique() != 1:
        raise Layer1ContractError("Layer 0 events must contain exactly one basin")
    if not frame["basin"].astype(str).str.lower().eq(basin).all():
        raise Layer1ContractError(f"Layer 0 events are not basin {basin}")
    if frame[["date", "grid_id"]].isna().any().any():
        raise Layer1ContractError("Layer 0 events have missing alignment keys")
    if frame.duplicated(["basin", "grid_id", "date"]).any():
        raise Layer1ContractError("Layer 0 events contain duplicate basin/grid/date rows")
    if frame[list(DEFAULT_INDICATORS)].isna().any().any():
        raise Layer1ContractError(
            "Layer 0 events must contain complete-case NDVI/LST/soil-moisture rows"
        )
    for column in ("stress_state",) + EVENT_FLAG_COLUMNS:
        if frame[column].isna().any():
            raise Layer1ContractError(f"Layer 0 events have missing {column}")
        if not set(frame[column].astype(int).unique()).issubset({0, 1}):
            raise Layer1ContractError(f"Layer 0 events have non-binary {column}")
    frame = frame.copy()
    frame["basin"] = basin
    frame["date"] = frame["date"].dt.to_period("M").dt.to_timestamp()
    frame.sort_values(["grid_id", "date"], kind="mergesort", inplace=True)
    frame.reset_index(drop=True, inplace=True)
    return frame
def _complete_monthly_grid(
    grid: pd.DataFrame,
    first: pd.Timestamp | None = None,
    last: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Insert absent calendar months without treating them as observations.
    By default the grid's own observed range is used. The caller may pass the
    basin-wide calendar range so every grid has the same union months.
    """
    grid = grid.sort_values("date", kind="mergesort").copy()
    if first is None:
        first = grid["date"].min().to_period("M").to_timestamp()
    if last is None:
        last = grid["date"].max().to_period("M").to_timestamp()
    months = pd.date_range(first, last, freq="MS")
    indexed = grid.set_index("date").reindex(months)
    indexed.index.name = "date"
    result = indexed.reset_index()
    result["observation_available"] = result["grid_id"].notna().astype(int)
    for column in ("basin", "grid_id", "lat", "lon"):
        result[column] = result[column].ffill().bfill()
    for column in EVENT_FLAG_COLUMNS:
        result[column] = result[column].fillna(0).astype(int)
    result["stress_state"] = result["stress_state"].where(
        result["observation_available"].eq(1)
    )
    if result["grid_id"].isna().any():
        raise Layer1ContractError("Unable to reconstruct grid identity after calendar reindex")
    result["month"] = result["date"].dt.month.astype(int)
    return result
def _assign_event_identity(grid: pd.DataFrame, tau_r: int) -> pd.DataFrame:
    """Assign stress-event identity and calendar-aware recovery timing.
    A stress start increments the event id. Missing observations never create a
    new event, never count as non-stress, and never bridge the recovery window.
    """
    result = grid.copy().reset_index(drop=True)
    count = len(result)
    event_ids = np.zeros(count, dtype=int)
    current_event = 0
    stress_state = result["stress_state"].to_numpy(dtype=float)
    stress_start = result["stress_start"].to_numpy(dtype=int)
    for index in range(count):
        if stress_start[index] == 1:
            current_event += 1
        elif current_event == 0 and stress_state[index] == 1:
            # A series may begin inside an already-active stress episode.
            current_event = 1
        event_ids[index] = current_event
    month_numbers = result["date"].to_numpy(dtype="datetime64[M]").astype("int64")
    stress_end = result["stress_end"].to_numpy(dtype=int)
    months_since_end = np.full(count, np.nan)
    last_end_month: int | None = None
    for index in range(count):
        # A new stress episode must not inherit the previous event's offset.
        if stress_start[index] == 1:
            last_end_month = None
        if stress_end[index] == 1:
            last_end_month = int(month_numbers[index])
        if last_end_month is not None:
            months_since_end[index] = int(month_numbers[index]) - last_end_month
    result["event_id"] = event_ids
    result["months_since_stress_end"] = months_since_end
    # Delay is assessed once, at the first observed non-stress month after the
    # bounded window. This prevents a long normal period from producing a run
    # of repeated "delayed" flags.
    post_window = (
        (result["event_id"] > 0)
        & (result["months_since_stress_end"] > tau_r)
        & (result["observation_available"] == 1)
        & (result["stress_state"] == 0)
    ).to_numpy()
    first_post = np.zeros(count, dtype=int)
    seen_events: set[int] = set()
    for index in range(count):
        event = int(event_ids[index])
        if post_window[index] and event not in seen_events:
            first_post[index] = 1
            seen_events.add(event)
    result["first_post_window_assessment"] = first_post
    result["recovery_phase_failure"] = (
        (result["recovery_window"] == 1) | (first_post == 1)
    ).astype(int)
    return result
def _indicator_recovery(
    grid: pd.DataFrame,
    indicator: str,
    parameters: dict[str, object],
    direction: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run RRM, RDI, stable recovery and failure classification for one indicator."""
    result = grid.copy().reset_index(drop=True)
    count = len(result)
    month = result["month"].to_numpy(dtype=int)
    value = result[indicator].to_numpy(dtype=float)
    observed = result["observation_available"].to_numpy(dtype=int)
    recovery_window = result["recovery_window"].to_numpy(dtype=int)
    event_id = result["event_id"].to_numpy(dtype=int)
    delta_months = result["months_since_stress_end"].to_numpy(dtype=float)
    baseline_input = result[["date", "stress_state", "recovery_window"]].copy()
    baseline_input["value"] = value
    baseline = compute_recovery_baseline(baseline_input)
    baseline_rows = [
        {
            "basin": result["basin"].iloc[0],
            "grid_id": result["grid_id"].iloc[0],
            "indicator": indicator,
            "month": month_number,
            "median": bounds["median"],
            "iqr": bounds["iqr"],
            "low": bounds["low"],
            "high": bounds["high"],
            "n_samples": bounds["n"],
        }
        for month_number, bounds in sorted(baseline.items())
    ]
    available = np.array([int(m in baseline) for m in month], dtype=int)
    rrm_median = np.full(count, np.nan)
    rrm_iqr = np.full(count, np.nan)
    rrm_low = np.full(count, np.nan)
    rrm_high = np.full(count, np.nan)
    in_envelope = np.full(count, np.nan)
    for index in range(count):
        bounds = baseline.get(int(month[index]))
        if bounds is None:
            continue
        rrm_median[index] = bounds["median"]
        rrm_iqr[index] = bounds["iqr"]
        rrm_low[index] = bounds["low"]
        rrm_high[index] = bounds["high"]
        if observed[index] == 1:
            in_envelope[index] = float(
                bounds["low"] <= value[index] <= bounds["high"]
            )
    # Map each row to its per-month baseline bounds; NaN if month unavailable
    baseline_bounds_list = []
    for m in month:
        b = baseline.get(int(m))
        if b is not None:
            baseline_bounds_list.append((b["low"], b["high"]))
        else:
            baseline_bounds_list.append((float("nan"), float("nan")))
    debt_input = pd.DataFrame(
        {
            "date": result["date"],
            "value": value,
            "month": month,
            "recovery_window": recovery_window,
            "recovery_event_id": event_id,
            "baseline_bounds": baseline_bounds_list,
        }
    )
    # compute_recovery_debt reads recovery_event_id/recovery_window directly and
    # applies the module's MIN_WIDTH (0.05) and MAX_RDI (100.0), which match the
    # configured rdi_epsilon/rdi_saturation for this run. The indicator
    # direction controls which envelope tail contributes adverse debt.
    debt = compute_recovery_debt(debt_input, baseline, direction=direction)
    instantaneous = debt["instantaneous_debt"].to_numpy(dtype=float)
    rdi = debt["recovery_debt_index"].to_numpy(dtype=float)
    # An absent calendar month is not an observation. Zero debt would falsely
    # imply "observed and recovered", so keep both indices missing.
    missing_observation = observed == 0
    instantaneous[missing_observation] = np.nan
    rdi[missing_observation] = np.nan
    # A month without enough stable baseline observations is unknown, not zero
    # debt. Keep the row missing while allowing later known months to continue
    # from the last known cumulative value.
    unknown_baseline = (
        (recovery_window == 1) & (observed == 1) & (available == 0)
    )
    instantaneous[unknown_baseline] = np.nan
    rdi[unknown_baseline] = np.nan
    k_stable = int(parameters["k_stable"])
    tau_r = int(parameters["tau_r"])
    stable_run = np.zeros(count, dtype=int)
    achieved = np.zeros(count, dtype=int)
    run = 0
    previous_event: int | None = None
    for index in range(count):
        if (
            recovery_window[index] == 1
            and observed[index] == 1
            and event_id[index] > 0
            and in_envelope[index] == 1
        ):
            if previous_event == event_id[index]:
                run += 1
            else:
                run = 1
        else:
            run = 0
        stable_run[index] = run
        if (
            run >= k_stable
            and recovery_window[index] == 1
            and pd.notna(delta_months[index])
            and delta_months[index] <= tau_r
        ):
            achieved[index] = 1
        previous_event = int(event_id[index]) if run > 0 else None
    failure_input = pd.DataFrame(
        {
            "value": value,
            "recovery_phase": result["recovery_phase_failure"].to_numpy(dtype=int),
            "recovery_achieved": achieved,
            "in_recovery_envelope": in_envelope,
            "months_since_stress_end": delta_months,
            "event_id": event_id,
            "observation_available": observed,
        }
    )
    failure = run_recovery_failure_detection(
        failure_input,
        tau_r=tau_r,
        min_post_recovery_months=int(parameters["false_recovery_lookahead_months"]),
        trend_window=int(parameters["degradation_window_months"]),
        slope_threshold=float(parameters["degradation_slope_threshold"]),
        indicator=indicator,
        event_column="event_id",
        observation_column="observation_available",
        direction=direction,
    )
    # Delayed recovery is an event-level failure: an event that recovered at any
    # point in its window is not delayed, even if the assessed row is later.
    ever_recovered = (
        pd.Series(achieved).groupby(pd.Series(event_id)).transform("max").to_numpy()
    )
    delayed = failure["delayed_recovery_failure"].to_numpy(dtype=int)
    delayed = np.where(ever_recovered == 1, 0, delayed)
    false_recovery = failure["false_recovery"].to_numpy(dtype=int)
    persistent = failure["persistent_degradation"].to_numpy(dtype=int)
    any_failure = ((delayed == 1) | (false_recovery == 1) | (persistent == 1)).astype(int)
    result[f"rrm_available_{indicator}"] = available
    result[f"rrm_median_{indicator}"] = rrm_median
    result[f"rrm_iqr_{indicator}"] = rrm_iqr
    result[f"rrm_low_{indicator}"] = rrm_low
    result[f"rrm_high_{indicator}"] = rrm_high
    result[f"in_envelope_{indicator}"] = in_envelope
    result[f"delta_{indicator}"] = instantaneous
    result[f"rdi_{indicator}"] = rdi
    result[f"stable_run_{indicator}"] = stable_run
    result[f"recovery_achieved_{indicator}"] = achieved
    result[f"delayed_recovery_failure_{indicator}"] = delayed
    result[f"false_recovery_{indicator}"] = false_recovery
    result[f"persistent_degradation_{indicator}"] = persistent
    result[f"recovery_failure_{indicator}"] = any_failure
    # Assessability is independent of the detected outcome. A grid-month is
    # assessable for false recovery only when it lies inside an active recovery
    # window, the indicator observation is present, and the calendar-month
    # baseline has finite bounds built from at least the configured minimum
    # number of stable samples. Missing or invalid baselines stay 0 (unknown).
    baseline_min_samples = int(parameters.get("baseline_min_samples", 8))
    false_recovery_assessable = np.zeros(count, dtype=int)
    for index in range(count):
        if recovery_window[index] != 1 or observed[index] != 1:
            continue
        bounds = baseline.get(int(month[index]))
        if bounds is None:
            continue
        if not (np.isfinite(bounds["low"]) and np.isfinite(bounds["high"])):
            continue
        if int(bounds["n"]) < baseline_min_samples:
            continue
        false_recovery_assessable[index] = 1
    # Persistent degradation is assessable where a full degradation trend
    # window of consecutive in-recovery months exists through the current row.
    trend_window = int(parameters["degradation_window_months"])
    in_recovery_phase = result["recovery_phase_failure"].to_numpy(dtype=int)
    persistent_degradation_assessable = (
        pd.Series(in_recovery_phase)
        .rolling(window=trend_window, min_periods=trend_window)
        .sum()
        .to_numpy()
        == trend_window
    ).astype(int)
    result[f"false_recovery_assessable_{indicator}"] = false_recovery_assessable
    result[f"persistent_degradation_assessable_{indicator}"] = (
        persistent_degradation_assessable
    )
    return result, pd.DataFrame(baseline_rows)
def _process_grid(
    grid: pd.DataFrame,
    indicators: tuple[str, ...],
    parameters: dict[str, object],
    first: pd.Timestamp | None = None,
    last: pd.Timestamp | None = None,
    direction_map: dict[str, str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if direction_map is None:
        direction_map = {indicator: "symmetric" for indicator in indicators}
    result = _complete_monthly_grid(grid, first=first, last=last)
    result = _assign_event_identity(result, int(parameters["tau_r"]))
    baselines = []
    for indicator in indicators:
        result, baseline = _indicator_recovery(
            result, indicator, parameters, direction_map[indicator]
        )
        baselines.append(baseline)
    # --- v2.0: mask rdi_* and delta_* to NaN outside recovery windows ---
    # Inactive-recovery-window months (recovery_window == 0) must not carry
    # zero values into SRRI aggregation or any downstream metric. This runs
    # once for every indicator after all indicator recovery passes complete.
    for indicator in indicators:
        rdi_col = result[f"rdi_{indicator}"]
        rdi_col_copy = rdi_col.copy()
        rdi_col_copy[result["recovery_window"] == 0] = np.nan
        result[f"rdi_{indicator}"] = rdi_col_copy
        delta_col = result[f"delta_{indicator}"]
        delta_col_copy = delta_col.copy()
        delta_col_copy[result["recovery_window"] == 0] = np.nan
        result[f"delta_{indicator}"] = delta_col_copy
    component_columns = [f"rdi_{indicator}" for indicator in indicators]
    # The canonical SRRI aggregator consumes the historical component names
    # (rdi_ndvi, rdi_lst, rdi_sm). Map soil-moisture RDI onto the canonical
    # rdi_sm alias on a copy so downstream consumers still see rdi_soil_moisture.
    srri_input = result.copy()
    if "rdi_soil_moisture" in result.columns:
        srri_input["rdi_sm"] = result["rdi_soil_moisture"]
    result["srri"] = aggregate_srri(
        srri_input,
        missing_policy=str(parameters["srri_missing_policy"]),
        min_components=int(
            parameters.get("srri_min_components", len(component_columns))
        ),
    )
    result["srri_components_available"] = (
        result[component_columns].notna().sum(axis=1).astype(int)
    )
    return result, pd.concat(baselines, ignore_index=True) if baselines else pd.DataFrame()
def _event_summary(
    grid_month: pd.DataFrame,
    indicators: tuple[str, ...],
    parameters: dict[str, object],
) -> pd.DataFrame:
    """Build one event row per grid/indicator with explicit assessability.
    Raw classification flags remain in the original integer columns. The
    ``*_assessed`` columns are nullable: 0/1 where the corresponding failure
    type could actually be evaluated, and NaN where it could not. This makes
    "assessed and absent" distinguishable from "not assessable" without
    changing the underlying classification logic.
    """
    rows: list[dict[str, object]] = []
    events = grid_month.loc[grid_month["event_id"] > 0].copy()
    if events.empty:
        return pd.DataFrame(columns=list(EVENT_SUMMARY_COLUMNS))
    expected_window = int(parameters["tau_r"])
    require_post = bool(
        parameters.get("event_assessability_require_post_window_followup", True)
    )
    for indicator in indicators:
        false_assessable_column = f"false_recovery_assessable_{indicator}"
        persistent_assessable_column = f"persistent_degradation_assessable_{indicator}"
        for (basin, grid_id, event_id), group in events.groupby(
            ["basin", "grid_id", "event_id"], sort=False
        ):
            starts = group.loc[group["stress_start"] == 1, "date"]
            ends = group.loc[group["stress_end"] == 1, "date"]
            window = group.loc[group["recovery_window"] == 1, "date"]
            window_months = int(len(window))
            has_stress_end = int(not ends.empty)
            has_recovery_window = int(window_months > 0)
            recovery_window_complete = int(window_months >= expected_window)
            has_post_window_followup = int(
                group.get(
                    "first_post_window_assessment",
                    pd.Series(0, index=group.index),
                ).max()
                == 1
            )
            if not has_stress_end:
                event_status = "no_stress_end"
            elif not has_recovery_window:
                event_status = "no_recovery_window"
            elif not recovery_window_complete:
                event_status = "incomplete_recovery_window"
            elif require_post and not has_post_window_followup:
                event_status = "insufficient_post_window_followup"
            else:
                event_status = "assessable"
            event_assessable = int(event_status == "assessable")
            delayed_assessable = int(has_post_window_followup)
            false_assessable = int(group[false_assessable_column].max()) if (
                false_assessable_column in group
            ) else 0
            persistent_assessable = (
                int(group[persistent_assessable_column].max())
                if persistent_assessable_column in group
                else 0
            )
            any_assessable = int(
                delayed_assessable or false_assessable or persistent_assessable
            )
            raw_delayed = int(group[f"delayed_recovery_failure_{indicator}"].max())
            raw_false = int(group[f"false_recovery_{indicator}"].max())
            raw_persistent = int(group[f"persistent_degradation_{indicator}"].max())
            raw_any = int(group[f"recovery_failure_{indicator}"].max())
            def assessed(raw: int, assessable: int) -> float:
                return float(raw) if assessable else np.nan
            assessed_any = (
                float(
                    int(
                        (raw_delayed if delayed_assessable else 0)
                        or (raw_false if false_assessable else 0)
                        or (raw_persistent if persistent_assessable else 0)
                    )
                )
                if any_assessable
                else np.nan
            )
            rows.append(
                {
                    "basin": basin,
                    "grid_id": grid_id,
                    "indicator": indicator,
                    "event_id": int(event_id),
                    "stress_start_date": starts.min() if not starts.empty else group["date"].min(),
                    "stress_end_date": ends.min() if not ends.empty else pd.NaT,
                    "recovery_window_start": window.min() if not window.empty else pd.NaT,
                    "recovery_window_end": window.max() if not window.empty else pd.NaT,
                    "recovery_window_months": window_months,
                    "recovery_achieved": int(group[f"recovery_achieved_{indicator}"].max()),
                    "delayed_recovery_failure": raw_delayed,
                    "false_recovery": raw_false,
                    "persistent_degradation": raw_persistent,
                    "recovery_failure": raw_any,
                    "max_rdi": group[f"rdi_{indicator}"].max(),
                    "event_status": event_status,
                    "event_assessable": event_assessable,
                    "has_stress_end": has_stress_end,
                    "has_recovery_window": has_recovery_window,
                    "recovery_window_complete": recovery_window_complete,
                    "has_post_window_followup": has_post_window_followup,
                    "delayed_recovery_assessable": delayed_assessable,
                    "false_recovery_assessable": false_assessable,
                    "persistent_degradation_assessable": persistent_assessable,
                    "recovery_failure_assessable": any_assessable,
                    "delayed_recovery_failure_assessed": assessed(
                        raw_delayed, delayed_assessable
                    ),
                    "false_recovery_assessed": assessed(raw_false, false_assessable),
                    "persistent_degradation_assessed": assessed(
                        raw_persistent, persistent_assessable
                    ),
                    "recovery_failure_assessed": assessed_any,
                }
            )
    return pd.DataFrame(rows)
def _safe_rate(numerator: int, denominator: int) -> float:
    return float(numerator) / float(denominator) if denominator else np.nan
def _indicator_diagnostics(
    grid_month: pd.DataFrame, indicators: tuple[str, ...], event_summary: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for indicator in indicators:
        events = event_summary.loc[event_summary["indicator"] == indicator]
        total = int(len(events))
        with_stress_end = int(events["has_stress_end"].sum()) if total else 0
        with_window = int(events["has_recovery_window"].sum()) if total else 0
        full_window = int(events["recovery_window_complete"].sum()) if total else 0
        delayed_assessable = (
            int(events["delayed_recovery_assessable"].sum()) if total else 0
        )
        false_assessable = (
            int(events["false_recovery_assessable"].sum()) if total else 0
        )
        persistent_assessable = (
            int(events["persistent_degradation_assessable"].sum()) if total else 0
        )
        any_failure_assessable = (
            int(events["recovery_failure_assessable"].sum()) if total else 0
        )
        event_assessable = int(events["event_assessable"].sum()) if total else 0
        recovered = int(events["recovery_achieved"].sum()) if total else 0
        delayed = int(events["delayed_recovery_failure"].sum()) if total else 0
        false_recovery = int(events["false_recovery"].sum()) if total else 0
        persistent = int(events["persistent_degradation"].sum()) if total else 0
        any_failure = int(events["recovery_failure"].sum()) if total else 0
        rows.append(
            {
                "basin": grid_month["basin"].iloc[0],
                "indicator": indicator,
                "rows_total": int(len(grid_month)),
                "rows_observed": int(grid_month["observation_available"].sum()),
                "rows_baseline_available": int(grid_month[f"rrm_available_{indicator}"].sum()),
                "rows_in_envelope": int((grid_month[f"in_envelope_{indicator}"] == 1).sum()),
                "rows_with_positive_debt": int((grid_month[f"delta_{indicator}"] > 0).sum()),
                "max_rdi": grid_month[f"rdi_{indicator}"].max(),
                "mean_rdi_in_recovery_window": grid_month.loc[
                    grid_month["recovery_window"] == 1, f"rdi_{indicator}"
                ].mean(),
                "events": total,
                "events_with_stress_end": with_stress_end,
                "events_with_recovery_window": with_window,
                "events_full_recovery_window": full_window,
                "events_assessable": event_assessable,
                "events_unassessable": total - event_assessable,
                "events_delayed_recovery_assessable": delayed_assessable,
                "events_false_recovery_assessable": false_assessable,
                "events_persistent_degradation_assessable": persistent_assessable,
                "events_recovery_failure_assessable": any_failure_assessable,
                "events_recovered": recovered,
                "events_delayed": delayed,
                "events_false_recovery": false_recovery,
                "events_persistent_degradation": persistent,
                "events_recovery_failure": any_failure,
                "recovered_rate_all_events_descriptive": _safe_rate(recovered, total),
                "recovered_rate_of_window_events": _safe_rate(recovered, with_window),
                "delayed_recovery_rate_of_assessable": _safe_rate(
                    delayed, delayed_assessable
                ),
                "false_recovery_rate_of_assessable": _safe_rate(
                    false_recovery, false_assessable
                ),
                "persistent_degradation_rate_of_assessable": _safe_rate(
                    persistent, persistent_assessable
                ),
                "recovery_failure_rate_of_assessable": _safe_rate(
                    any_failure, any_failure_assessable
                ),
                "recovery_failure_rate_all_events_descriptive": _safe_rate(
                    any_failure, total
                ),
            }
        )
    return pd.DataFrame(rows)
def _basin_monthly(
    grid_month: pd.DataFrame, indicators: tuple[str, ...]
) -> pd.DataFrame:
    frame = grid_month.copy()
    achieved_columns = [f"recovery_achieved_{indicator}" for indicator in indicators]
    failure_columns = [f"recovery_failure_{indicator}" for indicator in indicators]
    delayed_columns = [f"delayed_recovery_failure_{indicator}" for indicator in indicators]
    false_columns = [f"false_recovery_{indicator}" for indicator in indicators]
    persistent_columns = [f"persistent_degradation_{indicator}" for indicator in indicators]
    frame["any_recovery_achieved"] = frame[achieved_columns].max(axis=1)
    frame["any_recovery_failure"] = frame[failure_columns].max(axis=1)
    frame["any_delayed"] = frame[delayed_columns].max(axis=1)
    frame["any_false_recovery"] = frame[false_columns].max(axis=1)
    frame["any_persistent_degradation"] = frame[persistent_columns].max(axis=1)
    total_grids = int(frame["grid_id"].nunique())
    grouped = frame.groupby("date", sort=True)
    # v2.0: in-window SRRI metrics (primary recovery-debt metric)
    # Masks inactive-recovery-window records so they cannot contribute zero values.
    in_window_mask = grouped["recovery_window"] == 1
    in_window_observed_mask = grouped["observation_available"] == 1
    srri_in_window = grouped["srri"]
    srri_mean_in_window_list = []
    srri_median_in_window_list = []
    n_grids_with_srri_in_window_list = []
    n_grids_missing_srri_in_window_list = []
    for _, g in grouped:
        # Primary: SRRI only over in-window, observed grids
        iw_obs = g[(g["recovery_window"] == 1) & (g["observation_available"] == 1)]
        if len(iw_obs) > 0:
            srri_mean_in_window_list.append(float(iw_obs["srri"].mean()))
            srri_median_in_window_list.append(float(iw_obs["srri"].median()))
            n_grids_with_srri_in_window_list.append(int((iw_obs["srri"].notna()).sum()))
            n_grids_missing_srri_in_window_list.append(int((iw_obs["srri"].isna()).sum()))
        else:
            srri_mean_in_window_list.append(np.nan)
            srri_median_in_window_list.append(np.nan)
            n_grids_with_srri_in_window_list.append(0)
            n_grids_missing_srri_in_window_list.append(0)
    summary = pd.DataFrame(
        {
            "n_grids_total": total_grids,
            "n_grids_observed": grouped["observation_available"].sum(),
            "n_grids_with_srri": grouped["srri"].count(),
            "srri_mean": grouped["srri"].mean(),
            "srri_median": grouped["srri"].median(),
            "srri_std": grouped["srri"].std(),
            "srri_q25": grouped["srri"].quantile(0.25),
            "srri_q75": grouped["srri"].quantile(0.75),
            "n_recovery_window_grids": grouped["recovery_window"].sum(),
            "n_recovery_achieved_grids": grouped["any_recovery_achieved"].sum(),
            "n_recovery_failure_grids": grouped["any_recovery_failure"].sum(),
            "n_delayed_grids": grouped["any_delayed"].sum(),
            "n_false_recovery_grids": grouped["any_false_recovery"].sum(),
            "n_persistent_degradation_grids": grouped["any_persistent_degradation"].sum(),
            "n_events_started": grouped["stress_start"].sum(),
            "n_events_ended": grouped["stress_end"].sum(),
            # v2.0: in-window SRRI metrics (primary recovery-debt metric)
            "srri_mean_in_window": srri_mean_in_window_list,
            "srri_median_in_window": srri_median_in_window_list,
            "n_grids_with_srri_in_window": n_grids_with_srri_in_window_list,
            "n_grids_missing_srri_in_window": n_grids_missing_srri_in_window_list,
            # v2.0: all-month descriptive SRRI (separate from primary in-window metric)
            "srri_mean_all": grouped["srri"].mean(),
            "srri_median_all": grouped["srri"].median(),
        }
    ).reset_index()
    summary.insert(0, "basin", frame["basin"].iloc[0])
    summary["n_grids_missing_srri"] = (
        summary["n_grids_total"] - summary["n_grids_with_srri"]
    )
    return summary
def _write_csv(frame: pd.DataFrame, path: Path) -> str:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return sha256_file(path)
def _write_text(text: str, path: Path) -> str:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return sha256_file(path)
def _software_versions() -> dict[str, str]:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
CODE_FILES = (
    "rebound/pipeline/layer1.py",
    "rebound/pipeline/cli.py",
    "rebound/ingestion/gee_csv.py",
    "layer1_recovery/rrm/recovery_reference_model.py",
    "layer1_recovery/debt/recovery_debt_index.py",
    "layer1_recovery/failure/recovery_failure_detection.py",
    "layer1_recovery/metrics.py",
)
def _code_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parents[2]
    return {relative: sha256_file(root / relative) for relative in CODE_FILES}
def _peak_rss_mb() -> float:
    raw = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return raw / (1024.0 * 1024.0) if sys.platform == "darwin" else raw / 1024.0
def _direction_phrase(direction: str) -> str:
    if direction == "lower_is_stress":
        return "only values below the RRM envelope lower bound count as debt"
    if direction == "higher_is_stress":
        return "only values above the RRM envelope upper bound count as debt"
    if direction == "symmetric":
        return "both envelope tails count as debt (legacy symmetric mode)"
    raise Layer1ContractError(f"Unknown direction: {direction!r}")


def _scientific_documentation(
    basin: str,
    config: dict[str, object],
    config_sha: str,
    input_sha: str,
    direction_map: dict[str, str],
) -> str:
    direction_lines = [
        f"  - {indicator}: {direction_map[indicator]} — "
        f"{_direction_phrase(direction_map[indicator])}."
        for indicator in direction_map
    ]
    persistent_lines = []
    for indicator, direction in direction_map.items():
        if direction == "higher_is_stress":
            rule = "a sufficiently positive raw-value slope"
        elif direction == "lower_is_stress":
            rule = "a sufficiently negative raw-value slope"
        else:
            rule = "a sufficiently negative raw-value slope (legacy behaviour)"
        persistent_lines.append(f"  - {indicator}: {direction}; {rule}.")
    parameters = config.get("parameters", {})
    lines = [
        "# REBOUND Layer 1 scientific choices and interpretation",
        "",
        f"- Basin: {basin}",
        f"- Config SHA-256: {config_sha}",
        f"- Input Layer 0 SHA-256: {input_sha}",
        "",
        "## RDI",
        "",
        "- RDI uses raw indicator values with direction-aware, one-sided adverse-deviation assessment. The effective per-indicator map for this run is:",
        *direction_lines,
        "- One-sided RDI is the adopted REBOUND v2 implementation choice. It is not an equation explicitly prescribed by the existing paper specification (`rebound/reproduction/paper_spec.py` is silent on direction).",
        "- The RRM recovery envelope itself remains symmetric: both below-low and above-high values are evaluated for recovery assessment. The one-sided debt direction is applied on top of this symmetric envelope.",
        "- RDI and delta are NaN outside active recovery windows (recovery_window == 1). Outside recovery windows, no recovery-debt evaluation is active; zero RDI or delta does not imply zero ecological fragility.",
        f"- The configured epsilon (rdi_epsilon={parameters.get('rdi_epsilon')}) sets the minimum-width floor for the envelope. This is an implementation assumption, not manuscript-defined.",
        f"- Saturation at MAX_RDI={parameters.get('rdi_saturation', 100.0)} caps normalized debt to prevent ecological implausibility. This is an implementation assumption, not manuscript-defined.",
        "- RDI is event-local and resets at each new stress event and outside the recovery window. Cumulative debt continues from the last known value within the event's recovery window.",
        "",
        "## Persistent degradation",
        "",
        "- Persistent degradation uses the indicator-aware adverse trend direction:",
        *persistent_lines,
        f"- The trend window is {parameters.get('degradation_window_months')} months and the threshold magnitude is {parameters.get('degradation_slope_threshold')}; the configured magnitude is unchanged from v1.",
        "",
        "## SRRI",
        "",
        "- SRRI is the unweighted three-indicator mean (``rdi_ndvi``, ``rdi_lst``, ``rdi_sm``).",
        f"- ``missing_policy='{parameters.get('srri_missing_policy', 'propagate')}'`` (default): any missing component produces a missing SRRI; this preserves the historical missingness semantics.",
        "- ``missing_policy='available'``: mean of available (non-NaN) components is returned when at least ``min_components`` are present; otherwise NaN.",
        "- SRRI is active only inside recovery windows (recovery_window == 1). Outside windows, SRRI is NaN; zero SRRI outside a window does not prove zero ecological fragility.",
        "- Basin SRRI is an unweighted mean over grids with available SRRI. It is descriptive and its composition is affected by systematic seasonal missingness.",
        "",
        "## Missing baseline and assessability",
        "",
        "- A month with an unavailable calendar-month baseline is reported as NaN (unknown); cumulative debt continues from the last known value. Unavailable baselines represent unknown values, not zero debt.",
        "- False-recovery assessability is derived independently from the outcome: an active recovery window, an observed value, and a valid RRM baseline with at least the configured minimum sample count.",
        "- Raw grid-month flags remain integer 0/1. Event summaries add nullable assessed flags so 0 (assessed and absent) is distinguishable from NaN (not assessable).",
        "- Events with no stress end, no recovery window, an incomplete window or no post-window follow-up are explicitly labelled. They are not counted as successful or failed outcomes in assessed failure-rate denominators.",
        "- Missing or unavailable baseline bounds result in unassessable failure decisions rather than invented intervals.",
        "",
        "## Scope",
        "",
        "These outputs are descriptive Layer 1 recovery diagnostics. They do not establish causal attribution, statistical significance, area-weighted basin risk, or downstream fragility conclusions.",
        "",
        "## V1 Historical Behaviour (for reference)",
        "",
        "- v1 used symmetric envelope directions: both below-low and above-high values counted as debt. The v1 evidence track remains preserved and is not overwritten by v2 runs.",
        "",
    ]
    return "\n".join(lines)
def run_layer1_basin(
    *,
    config_path: Path,
    output_dir: Path,
    basin: str,
) -> dict[str, object]:
    """Run corrected Layer 1 for one basin into a fresh directory."""
    if output_dir.exists():
        raise FileExistsError(f"Refusing to reuse output directory: {output_dir}")
    config = load_config(config_path)
    basin = basin.lower()
    indicators = tuple(str(item) for item in config["indicators"])
    if not indicators or not set(indicators).issubset(set(DEFAULT_INDICATORS)):
        raise Layer1ContractError(
            f"Layer 1 indicators must be a subset of {DEFAULT_INDICATORS}"
        )
    parameters = config["parameters"]
    if not isinstance(parameters, dict):
        raise Layer1ContractError("Layer 1 parameters must be a mapping")
    required_parameters = {
        "baseline_min_samples",
        "rdi_epsilon",
        "rdi_saturation",
        "tau_r",
        "k_stable",
        "false_recovery_lookahead_months",
        "degradation_window_months",
        "degradation_slope_threshold",
        "srri_missing_policy",
    }
    missing = sorted(required_parameters - set(parameters))
    if missing:
        raise Layer1ContractError(
            f"Layer 1 parameters missing: {', '.join(missing)}"
        )
    direction_map = _resolve_direction_map(config, indicators)
    events_path, manifest_path, layer0_record, basin_record = _layer0_input(
        config, config_path, basin
    )
    events = read_layer0_events(events_path, basin)
    input_sha = sha256_file(events_path)
    config_sha = sha256_file(config_path)
    manifest_sha = sha256_file(manifest_path)
    started = time.perf_counter()
    # One union calendar for the whole basin so grid-level missingness is
    # comparable and absent rows are explicit rather than silently dropped.
    first_month = events["date"].min().to_period("M").to_timestamp()
    last_month = events["date"].max().to_period("M").to_timestamp()
    grid_outputs = []
    baseline_outputs = []
    for grid_id, grid in events.groupby("grid_id", sort=True):
        processed, baselines = _process_grid(
            grid,
            indicators,
            parameters,
            first=first_month,
            last=last_month,
            direction_map=direction_map,
        )
        grid_outputs.append(processed)
        if not baselines.empty:
            baseline_outputs.append(baselines)
    if not grid_outputs:
        raise Layer1ContractError(f"No grid groups were processed for {basin}")
    grid_month = pd.concat(grid_outputs, ignore_index=True)
    grid_month.sort_values(["grid_id", "date"], kind="mergesort", inplace=True)
    grid_month.reset_index(drop=True, inplace=True)
    baselines = (
        pd.concat(baseline_outputs, ignore_index=True)
        if baseline_outputs
        else pd.DataFrame()
    )
    event_summary = _event_summary(grid_month, indicators, parameters)
    diagnostics = _indicator_diagnostics(grid_month, indicators, event_summary)
    basin_monthly = _basin_monthly(grid_month, indicators)
    elapsed = time.perf_counter() - started
    output_dir.mkdir(parents=True, exist_ok=False)
    basin_dir = output_dir / basin
    documentation_path = output_dir / "SCIENTIFIC_CHOICES.md"
    documentation_sha = _write_text(
        _scientific_documentation(
            basin, config, config_sha, input_sha, direction_map
        ),
        documentation_path,
    )
    event_status_counts = (
        event_summary.drop_duplicates(["grid_id", "event_id"])["event_status"]
        .value_counts()
        .sort_index()
        .to_dict()
        if not event_summary.empty
        else {}
    )
    outputs = {
        "grid_month_recovery": (grid_month, basin_dir / "grid_month_recovery.csv"),
        "rrm_baselines": (baselines, basin_dir / "rrm_baselines.csv"),
        "recovery_event_summary": (event_summary, basin_dir / "recovery_event_summary.csv"),
        "indicator_diagnostics": (diagnostics, basin_dir / "indicator_diagnostics.csv"),
        "basin_monthly_srri": (basin_monthly, basin_dir / "basin_monthly_srri.csv"),
    }
    output_hashes = {
        name: _write_csv(frame, path) for name, (frame, path) in outputs.items()
    }
    unresolved = [
        "Baseline minimum stable samples is an implementation assumption.",
        "Stable historical period is operationally defined as non-stress, non-recovery observations.",
        "RDI is event-local and resets at each new stress event and outside the recovery window.",
        "Missing baseline months are treated as unknown (NaN), not zero debt; cumulative debt continues from the last known value.",
        "Missing calendar months are never treated as observations and never bridge an event or recovery window.",
        "False-recovery lookahead and persistent-degradation slope/window are configurable operational definitions.",
        "SRRI uses the configured component set and propagates missing components by default.",
        "Grid-to-basin SRRI aggregation is an unweighted mean over grids with available SRRI.",
    ]
    manifest = {
        "run_id": str(config["run_id"]),
        "mode": str(config.get("mode", "corrected-research")),
        "status": "completed-layer1-basin",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "basin": basin,
        "config_path": str(config_path),
        "config_sha256": config_sha,
        "code_hashes": _code_hashes(),
        "layer0_manifest_path": str(manifest_path),
        "layer0_manifest_sha256": manifest_sha,
        "layer0_config_sha256": layer0_record.get("config_sha256"),
        "layer0_run_id": layer0_record.get("run_id"),
        "layer0_status": layer0_record.get("status"),
        "input_path": str(events_path),
        "input_sha256": input_sha,
        "software_versions": _software_versions(),
        "random_seed": int(config.get("seed", 42)),
        "manuscript_parameters": {
            key: value
            for key, value in config.get("manuscript_parameters", {}).items()
            if key not in {"rdi_epsilon", "rdi_saturation"}
        },
        "parameters": parameters,
        "effective_configuration": config,
        "rdi_direction_map": direction_map,
        "persistent_degradation_direction_convention": {
            indicator: (
                "higher_is_stress: adverse slope is positive"
                if direction == "higher_is_stress"
                else (
                    "lower_is_stress: adverse slope is negative"
                    if direction == "lower_is_stress"
                    else "symmetric legacy: adverse slope is negative"
                )
            )
            for indicator, direction in direction_map.items()
        },
        "baseline_configuration": {
            "method": "per-calendar-month median/IQR",
            "gamma": parameters.get("rrm_gamma"),
            "min_samples": parameters.get("baseline_min_samples"),
            "min_width": 0.05,
            "sample_rule": "stable non-stress, non-recovery observations",
        },
        "missingness_policy": {
            "srri": parameters.get("srri_missing_policy"),
            "rdi": "NaN outside recovery window, missing observations, or unknown baseline",
            "imputation": "none",
        },
        "execution_scope": {
            "basin": basin,
            "grids": int(events["grid_id"].nunique()),
            "calendar": "basin-wide union months",
            "layer0_input": str(events_path),
        },
        "implementation_assumptions": {
            "rdi_epsilon": {
                "value": config["parameters"]["rdi_epsilon"],
                "rationale": "Implementation assumption for RDI normalization ceiling; not manuscript-defined. Controls maximum RDI value before capping at MAX_RDI=100.",
                "sensitivity": "Researchers should validate sensitivity to this threshold per indicator."
            },
            "rdi_saturation": {
                "value": config["parameters"]["rdi_saturation"],
                "rationale": "Implementation assumption for RDI saturation ceiling; not manuscript-defined. Caps normalized debt at 100 to prevent ecological implausibility.",
                "sensitivity": "Researchers should validate sensitivity to this saturation level per indicator."
            }
        },
        "scientific_choices": config.get("scientific_choices", ),
        "documentation": str(documentation_path.relative_to(output_dir)),
        "documentation_sha256": documentation_sha,
        "unresolved_scientific_decisions": config.get(
            "unresolved_scientific_decisions", unresolved
        ),
        "calendar": {
            "first_month": first_month.strftime("%Y-%m"),
            "last_month": last_month.strftime("%Y-%m"),
            "months": int(len(pd.date_range(first_month, last_month, freq="MS"))),
        },
        "basin_counts": {
            "union_grid_months": int(len(grid_month)),
            "observed_grid_months": int(grid_month["observation_available"].sum()),
            "missing_grid_months": int((grid_month["observation_available"] == 0).sum()),
            "grids": int(grid_month["grid_id"].nunique()),
            "srri_available_grid_months": int(grid_month["srri"].notna().sum()),
            "srri_missing_grid_months": int(grid_month["srri"].isna().sum()),
            "recovery_window_grid_months": int(grid_month["recovery_window"].sum()),
            **{
                f"{indicator}_rdi_available": int(
                    grid_month[f"rdi_{indicator}"].notna().sum()
                )
                for indicator in indicators
            },
        },
        "event_status_counts": event_status_counts,
        "layer0_counts": basin_record,
        "outputs": {name: str(path.relative_to(output_dir)) for name, (_, path) in outputs.items()},
        "output_hashes": output_hashes,
        "row_counts": {name: int(len(frame)) for name, (frame, _) in outputs.items()},
        "runtime_seconds": float(elapsed),
        "peak_rss_mb": float(_peak_rss_mb()),
        "downstream_not_run": [
            "curvature",
            "afri",
            "ml_validation",
            "stability",
            "intervention",
            "spi_validation",
            "frontend_expansion",
        ],
    }
    manifest_path_out = output_dir / "run_manifest.json"
    manifest_path_out.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    manifest["manifest_sha256"] = sha256_file(manifest_path_out)
    return manifest