# Release notes — Recovery Memory & Twin-Drought extension

## Scope

This release adds the Recovery Memory & Twin-Drought research extension to the
REBOUND corrected research foundation.

- **Base branch:** `rebound-public`
- **Base commit:** `5c57dc255cc684dd30ee0443a588bea281d2d4bd`
- **Feature branch:** `feature/recovery-memory-release`
- **Parent:** `67984e984bb45939ff13dbbc7a3ca30d43a1773e`

The release preserves the existing scientific methodology, event definitions,
eligibility rules, matching algorithms, thresholds, estimands and seeds. It does
not change any archived result.

## What is included

### Recovery Memory implementation

- Event reconstruction, assessability and prior-known eligibility
- D1/D0 inherited-state definitions
- Within-grid and between-grid matching
- Experiments A–D, phase-space description and pattern atlas
- v1 pipeline and v1.1 read-only adjudication
- Read-only API and Streamlit twin-event inspector
- Focused tests

### Provenance

- The four `layer1_recovery` files at the exact hashes recorded in the Layer 1
  v2 run manifests
- `rebound/pipeline/layer1.py` and `configs/layer1_v2.json` at their recorded
  hashes
- The Layer 1 v2 and Stage 3 runners
- Archived `implementation_v1` and `implementation_v1_1` bundles with their
  manifests
- Complete input manifest and deterministic verification script

### Documentation

- `docs/RECOVERY_MEMORY.md`
- README Recovery Memory section
- Release notes (this file)

## What is excluded

- Unrelated Stage 3/4/5 dashboard modifications
- Unrelated historical scripts and root-level intermediate CSVs
- Stale `results/corrected/final_sha256_manifest.json`
- Raw GEE/IMD inputs and the 2.74 GB Layer 0/Layer 1/Stage 3 intermediates
- `results/validation/`, `results/corrected/_superseded/`, Stage 4 and Stage 5
  result bundles

## Reference results

| Quantity | Value |
|---|---:|
| Grid events reconstructed | 102,294 |
| Assessable events | 37,963 |
| Prior-known events | 29,096 |
| Eligible events | 13,123 |
| D1 / D0 | 2,103 / 11,020 |
| All three recovery times | 7,137 |
| Within-grid pairs | 363 |
| Between-grid pairs | 2,031 |
| Preferred all-pairs | 2,037 |

| Comparison | Risk difference | 95% CI |
|---|---:|---:|
| Within-grid (M0) | +0.2231 | 0.1621, 0.2841 |
| Between-grid | −0.0266 | −0.0497, −0.0005 |
| Preferred all-pairs | +0.0034 | −0.0221, 0.0290 |

All estimates are **observational and associational**. They do not establish
causality, ecological mechanisms, thresholds, tipping points or irreversibility.

## Reproduction-aware changes

- `pyarrow` is now a declared runtime dependency (Parquet is used by both
  pipelines).
- `requests` is declared for the Streamlit twin-event inspector.
- v1 and v1.1 can be run with safe output paths through
  `python -m rebound.research_extensions.recovery_memory.release_cli`;
  v1.1 also accepts `--v1-dir`.
- Both release entry points refuse to write into a non-empty output directory
  unless `--overwrite` is supplied. The scientific pipeline modules are
  unchanged from the archived provenance.
- Recovery Memory figures are included despite the global `*.png` ignore rule.
- A complete input manifest and `scripts/verify_recovery_memory_inputs.py` were
  added.

## Data hosting

**PENDING.** The 25 external inputs (~2.74 GB) are not in ordinary Git history
and no permanent hosting URL is asserted. A local staging bundle has been
prepared outside the repository with manifest-relative paths, an external-input
manifest, a full 30-input manifest, a verification report, a standalone
verifier, and `SHA256SUMS`.

Verification against the original workspace: **30/30 inputs**, no missing files,
no size mismatches, no SHA-256 mismatches. Verification against the staged
bundle: **25/25 external inputs**.

Publish the bundle as a versioned release asset with `SHA256SUMS`. Do not commit
the data to ordinary Git history.

## Known provenance caveat

Two archived provenance files record the original absolute build root as
metadata. They are not credentials, and they are left byte-identical so that the
v1 → v1.1 hash chain remains valid. Path-independent release metadata is provided
by `docs/recovery_memory_provenance_sidecar.json`, which records their hashes and
maps the absolute root to `<REPO_ROOT>`. See `docs/RECOVERY_MEMORY.md` §9.1.

## Verification

See `docs/RECOVERY_MEMORY.md` §12. Archived manifests: v1 30/30 inputs and
53/53 outputs; v1.1 24/24 inputs and 37/37 outputs. Figures are included for
inspection; numeric tables and manifests are the primary reproducibility checks.
