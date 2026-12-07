"""Safe, planning-only CLI for a future REBOUND execution interface.

The CLI intentionally has no command that executes a scientific pipeline or
writes an output. It validates declared paths and emits a JSON run plan so a
future approved runner can create a manifest before doing work.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence


BASINS = ("narmada", "mahanadi", "sabarmati", "godavari", "krishna", "kaveri")


def _existing_file(value: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"Input file does not exist: {path}")
    return path


def _basin(value: str) -> str:
    normalized = value.lower()
    if normalized not in BASINS:
        raise argparse.ArgumentTypeError(
            f"Unknown basin '{value}'. Choose one of: {', '.join(BASINS)}"
        )
    return normalized


def _absent_output(value: str) -> Path:
    path = Path(value)
    if path.exists():
        raise argparse.ArgumentTypeError(
            f"Output path already exists and will not be overwritten: {path}"
        )
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rebound")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate", help="Validate a declared input file only")
    validate.add_argument("--input", required=True, type=_existing_file)
    validate.add_argument("--required-column", action="append", default=[])

    plan = subparsers.add_parser("plan", help="Validate a non-destructive future run plan")
    plan.add_argument("--input", required=True, type=_existing_file)
    plan.add_argument("--basin", required=True, type=_basin)
    plan.add_argument("--output-dir", required=True, type=_absent_output)
    plan.add_argument("--config", type=_existing_file)
    plan.add_argument("--manifest", type=_absent_output)
    return parser


def _read_columns(path: Path) -> list[str]:
    """Read only the header line; no analytical data are loaded or transformed."""
    with path.open(encoding="utf-8") as stream:
        header = stream.readline().rstrip("\n\r")
    if not header:
        raise ValueError(f"Input file has no header: {path}")
    return header.split(",")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    columns = _read_columns(args.input)

    if args.command == "validate":
        missing = sorted(set(args.required_column) - set(columns))
        if missing:
            raise SystemExit(f"Missing required columns: {', '.join(missing)}")
        print(json.dumps({"input": str(args.input), "columns": columns, "valid": True}))
        return 0

    plan = {
        "mode": "plan-only",
        "basin": args.basin,
        "input": str(args.input),
        "input_columns": columns,
        "config": str(args.config) if args.config else None,
        "output_dir": str(args.output_dir),
        "manifest": str(args.manifest) if args.manifest else None,
        "will_write": False,
    }
    print(json.dumps(plan, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
