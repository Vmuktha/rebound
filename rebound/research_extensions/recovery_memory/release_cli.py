"""Safe release entry points for the Recovery Memory pipelines.

The scientific modules under ``recovery_memory`` and ``recovery_memory.adjudication``
are unchanged from the archived v1/v1.1 provenance. This module adds only the
filesystem plumbing needed for reproduction:

* ``--output-dir`` points either pipeline at a fresh directory;
* ``--v1-dir`` points the adjudication at a frozen v1 bundle;
* a non-empty output directory is refused unless ``--overwrite`` is supplied.

Examples::

    python -m rebound.research_extensions.recovery_memory.release_cli v1 \
        --output-dir results/research_extensions/recovery_memory/_scratch/v1

    python -m rebound.research_extensions.recovery_memory.release_cli v1.1 \
        --v1-dir results/research_extensions/recovery_memory/implementation_v1 \
        --output-dir results/research_extensions/recovery_memory/_scratch/v1_1
"""

from __future__ import annotations

import argparse
from pathlib import Path


def _prepare_output(output_dir: Path, overwrite: bool) -> None:
    """Refuse to write into a non-empty directory without explicit consent."""
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise SystemExit(
            f"Refusing to overwrite non-empty output directory: {output_dir}\n"
            "Choose a fresh --output-dir, or pass --overwrite to replace it deliberately."
        )
    output_dir.mkdir(parents=True, exist_ok=True)


def _run_v1(args: argparse.Namespace) -> int:
    from . import config, pipeline

    if args.output_dir is not None:
        config.OUT = args.output_dir.expanduser().resolve()
    _prepare_output(config.OUT, args.overwrite)
    return pipeline.main()


def _run_v1_1(args: argparse.Namespace) -> int:
    from .adjudication import config as adjudication_config
    from .adjudication import pipeline as adjudication_pipeline

    if args.v1_dir is not None:
        adjudication_config.V1 = args.v1_dir.expanduser().resolve()
    if not adjudication_config.V1.is_relative_to(adjudication_config.ROOT):
        raise SystemExit(
            f"--v1-dir must be inside the repository root ({adjudication_config.ROOT}); "
            f"got {adjudication_config.V1}"
        )
    if args.output_dir is not None:
        adjudication_config.OUT = args.output_dir.expanduser().resolve()
    _prepare_output(adjudication_config.OUT, args.overwrite)
    return adjudication_pipeline.main()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Recovery Memory v1 or v1.1 with safe output paths."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    v1 = commands.add_parser("v1", help="Run the implementation v1 pipeline.")
    v1.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Fresh output directory (default: archived implementation_v1).",
    )
    v1.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow writing into a non-empty output directory.",
    )
    v1.set_defaults(func=_run_v1)

    v11 = commands.add_parser("v1.1", help="Run the v1.1 adjudication pipeline.")
    v11.add_argument(
        "--v1-dir",
        type=Path,
        default=None,
        help="Frozen implementation_v1 bundle (default: archived implementation_v1).",
    )
    v11.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Fresh output directory (default: archived implementation_v1_1).",
    )
    v11.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow writing into a non-empty output directory.",
    )
    v11.set_defaults(func=_run_v1_1)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
