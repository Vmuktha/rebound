# Safe execution interface

`python -m rebound.cli` is intentionally planning-only. It cannot execute a pipeline, create a directory, write a manifest, or overwrite a result.

Available commands:

```bash
python -m rebound.cli validate --input path/to/input.csv --required-column date
python -m rebound.cli plan --input path/to/input.csv --basin mahanadi \
  --output-dir results/corrected/proposed-run --manifest manifests/proposed-run.json
```

`validate` reads only the CSV header. `plan` verifies that input/configuration paths exist and that declared output and manifest paths do not already exist, then prints an auditable JSON plan with `will_write: false`.

An approved execution phase must add a separate `run` command that validates data contracts, records a manifest before processing, requires an explicit new output directory, protects historical results, and records the selected configuration, commit, package versions, and random seeds.
