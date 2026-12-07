"""Feature and target lineage checks used before predictive evaluation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


class LineageError(ValueError):
    """Raised when a predictor is derived from an evaluation target."""


def assert_no_target_leakage(
    features: Sequence[str],
    target: str,
    lineage: Mapping[str, Sequence[str]],
) -> None:
    """Reject direct and ancestral overlap between model features and target.

    ``lineage`` maps each field to the raw or derived fields used to construct
    it. A target itself is always considered part of its own lineage.
    """
    target_sources = set(lineage.get(target, ())) | {target}
    conflicts: dict[str, list[str]] = {}
    for feature in features:
        sources = set(lineage.get(feature, ())) | {feature}
        overlap = sorted(sources & target_sources)
        if overlap:
            conflicts[feature] = overlap
    if conflicts:
        details = "; ".join(f"{name}: {', '.join(values)}" for name, values in conflicts.items())
        raise LineageError(f"Target leakage for '{target}' via {details}")


def assert_independent_evaluation(
    predictor_lineage: Sequence[str], label_lineage: Sequence[str]
) -> None:
    """Require an evaluation label that shares no construction inputs with a predictor."""
    overlap = sorted(set(predictor_lineage) & set(label_lineage))
    if overlap:
        raise LineageError(
            "Predictor and evaluation label are not independent; shared lineage: "
            + ", ".join(overlap)
        )
