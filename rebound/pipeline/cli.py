"""Non-destructive command line for Phase 5 supported stages."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rebound.pipeline.phase5 import run_phase5_layer0
from rebound.pipeline.reporting import summarize_layer0_runs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rebound-pipeline")
    commands = parser.add_subparsers(dest="command", required=True)
    layer0 = commands.add_parser("phase5-layer0", help="Run canonical alignment + supported Layer 0 only")
    layer0.add_argument("--config", type=Path, default=Path("configs/phase5_v1.json"))
    layer0.add_argument("--output-dir", type=Path, required=True)
    layer0.add_argument("--basin", action="append", dest="basins")
    summary = commands.add_parser("phase5-summary", help="Summarize completed Phase 5 Layer 0 runs only")
    summary.add_argument("--run-root", type=Path, required=True)
    summary.add_argument("--output-dir", type=Path, required=True)
    summary.add_argument("--manifest", type=Path, action="append", dest="manifests", required=True, help="One selected completed run_manifest.json per basin")
    args = parser.parse_args(argv)
    if args.command == "phase5-layer0":
        result = run_phase5_layer0(config_path=args.config, output_dir=args.output_dir, basins=args.basins)
    else:
        result = summarize_layer0_runs(args.run_root, args.output_dir, args.manifests)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
