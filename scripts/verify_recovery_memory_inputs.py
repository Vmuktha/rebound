#!/usr/bin/env python3
"""Verify the Recovery Memory inputs against the release manifest.

The manifest at ``docs/recovery_memory_inputs_manifest.json`` records the
relative path, byte size, SHA-256, dataset identity and role of every input
consumed by the v1 and v1.1 pipelines. The large Layer 0/Layer 1/Stage 3 files
are distributed outside ordinary Git history; place them under the expected
relative paths (or point ``--root`` at the directory that contains them) and
run this script before reproducing results.

Exit status is non-zero if any required file is missing or differs in size or
SHA-256.

Example::

    python scripts/verify_recovery_memory_inputs.py
    python scripts/verify_recovery_memory_inputs.py --root /mnt/rebound-inputs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Verify Recovery Memory input files against the release manifest."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=default_root,
        help="Directory containing the manifest-relative input paths (default: repository root).",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=default_root / "docs" / "recovery_memory_inputs_manifest.json",
        help="Path to the input manifest JSON.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit the verification result as JSON instead of a human summary.",
    )
    args = parser.parse_args(argv)

    if not args.manifest.is_file():
        print(f"ERROR: manifest not found: {args.manifest}", file=sys.stderr)
        return 2

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    inputs = manifest.get("inputs", [])
    if not inputs:
        print("ERROR: manifest contains no inputs", file=sys.stderr)
        return 2

    failures: list[dict[str, object]] = []
    verified = 0
    verified_bytes = 0

    for entry in inputs:
        relative = str(entry["path"])
        path = args.root / relative
        required = bool(entry.get("required", True))
        if not path.is_file():
            if required:
                failures.append({"path": relative, "reason": "missing"})
            continue
        size = path.stat().st_size
        if size != int(entry["bytes"]):
            failures.append(
                {
                    "path": relative,
                    "reason": "size_mismatch",
                    "expected_bytes": int(entry["bytes"]),
                    "actual_bytes": size,
                }
            )
            continue
        digest = sha256_file(path)
        if digest != str(entry["sha256"]):
            failures.append(
                {
                    "path": relative,
                    "reason": "sha256_mismatch",
                    "expected_sha256": str(entry["sha256"]),
                    "actual_sha256": digest,
                }
            )
            continue
        verified += 1
        verified_bytes += size

    result = {
        "manifest": str(args.manifest),
        "root": str(args.root),
        "inputs_declared": len(inputs),
        "inputs_verified": verified,
        "bytes_verified": verified_bytes,
        "failures": failures,
        "ok": not failures,
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Manifest: {args.manifest}")
        print(f"Root:     {args.root}")
        print(
            f"Verified: {verified}/{len(inputs)} inputs "
            f"({verified_bytes / 1e9:.3f} GB)"
        )
        if failures:
            print("Failures:")
            for failure in failures:
                print(f"  {failure['reason']}: {failure['path']}")
        else:
            print("All declared inputs are present and match the recorded SHA-256.")

    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
