# Reproducibility protocol

This repository is not yet a complete reproducibility package. A defensible run must supply data under the documented layout, pin the environment, record every script invocation and seed, and direct outputs to a fresh, versioned run directory outside historical artifacts.

For each future run, record: commit identifier, Python and package versions, command line, input manifest identifiers and SHA-256 values, random seeds, working directory, output paths, and a statement of whether the run is a faithful reproduction or corrected research.

Do not overwrite `results/published/`. Store corrected outputs in a dated, reviewable bundle under `results/corrected/` only after approval. Large outputs should be retained externally and referenced by immutable object identifier and checksum.
