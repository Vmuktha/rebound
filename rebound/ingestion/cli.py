"""CLI for chunked raw-data inventory and non-overwriting canonical ingestion."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from dataclasses import asdict

from rebound.ingestion.gee_csv import ingest_raw_csv, inspect_raw_csv, inventory_raw_root


def _path(value: str) -> Path:
    return Path(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rebound-ingest")
    commands = parser.add_subparsers(dest="command", required=True)
    inventory = commands.add_parser("inventory", help="Chunk-inspect an entire raw export root")
    inventory.add_argument("--raw-root", required=True, type=_path)
    inventory.add_argument("--manifest", required=True, type=_path)
    inventory.add_argument("--chunksize", type=int, default=100_000)
    inspect = commands.add_parser("inspect", help="Chunk-inspect one raw export")
    inspect.add_argument("--input", required=True, type=_path)
    inspect.add_argument("--manifest", required=True, type=_path)
    inspect.add_argument("--chunksize", type=int, default=100_000)
    combine = commands.add_parser("combine", help="Combine completed one-file manifests")
    combine.add_argument("--manifest-dir", required=True, type=_path)
    combine.add_argument("--manifest", required=True, type=_path)
    ingest = commands.add_parser("ingest", help="Chunk-ingest one raw export without overwriting")
    ingest.add_argument("--input", required=True, type=_path)
    ingest.add_argument("--output", required=True, type=_path)
    ingest.add_argument("--summary", required=True, type=_path)
    ingest.add_argument("--chunksize", type=int, default=100_000)
    ingest_all = commands.add_parser("ingest-all", help="Validate and ingest all six-basin raw exports into a new run directory")
    ingest_all.add_argument("--raw-root", required=True, type=_path)
    ingest_all.add_argument("--output-dir", required=True, type=_path)
    ingest_all.add_argument("--manifest", required=True, type=_path)
    ingest_all.add_argument("--chunksize", type=int, default=100_000)
    args = parser.parse_args(argv)
    if args.command == "inventory":
        if args.manifest.exists():
            raise SystemExit(f"Refusing to overwrite manifest: {args.manifest}")
        result = inventory_raw_root(args.raw_root, chunksize=args.chunksize)
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    elif args.command == "inspect":
        if args.manifest.exists():
            raise SystemExit(f"Refusing to overwrite manifest: {args.manifest}")
        result = asdict(inspect_raw_csv(args.input, chunksize=args.chunksize))
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    elif args.command == "combine":
        if args.manifest.exists():
            raise SystemExit(f"Refusing to overwrite manifest: {args.manifest}")
        files = sorted(args.manifest_dir.glob("*.json"))
        if not files:
            raise SystemExit(f"No one-file manifests found in: {args.manifest_dir}")
        result = {
            "raw_root": "mixed paths; see files[].source_path",
            "files": [json.loads(path.read_text(encoding="utf-8")) for path in files],
        }
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    elif args.command == "ingest-all":
        if args.output_dir.exists():
            raise SystemExit(f"Refusing to reuse output directory: {args.output_dir}")
        if args.manifest.exists():
            raise SystemExit(f"Refusing to overwrite manifest: {args.manifest}")
        inventory = inventory_raw_root(args.raw_root, chunksize=args.chunksize)
        quality_failures = [
            item for item in inventory["files"]
            if item["duplicate_grid_date_records"] or item["invalid_dates"] or item["invalid_geometries"]
        ]
        if quality_failures:
            raise SystemExit("Refusing ingestion because one or more source quality checks failed")
        outputs = []
        for source in sorted(args.raw_root.glob("*/*.csv")):
            basin, indicator = source.parent.name.lower(), source.stem
            output = args.output_dir / basin / f"{indicator}_canonical.csv"
            outputs.append(ingest_raw_csv(source, output_path=output, chunksize=args.chunksize))
        result = {"mode": "six-basin-raw-ingestion", "inventory": inventory, "outputs": outputs}
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    else:
        if args.summary.exists():
            raise SystemExit(f"Refusing to overwrite summary: {args.summary}")
        quality = inspect_raw_csv(args.input, chunksize=args.chunksize)
        if quality.duplicate_grid_date_records:
            raise SystemExit(
                "Refusing ingestion: source has duplicate canonical grid/date records: "
                f"{quality.duplicate_grid_date_records}"
            )
        result = ingest_raw_csv(args.input, output_path=args.output, chunksize=args.chunksize)
        result["source_quality"] = asdict(quality)
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
