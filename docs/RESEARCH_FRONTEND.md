# REBOUND research frontend

A read-only Streamlit frontend over the corrected REBOUND result packages. It
does not recompute, regenerate, rename, or delete any scientific artifact. Every
displayed value is served by a local, read-only HTTP API that reads the immutable
CSV/JSON/parquet files under `results/`.

## Launch

Single documented command:

```bash
bash scripts/start_app.sh
```

The script:

1. Starts the read-only API on `http://127.0.0.1:8000`
   (`python -m rebound.api.server`).
2. Polls `/api/health` until the API is healthy (or fails loudly).
3. Starts Streamlit on `http://127.0.0.1:8501` with `REBOUND_API_URL` set.

Overrides:

```bash
REBOUND_API_PORT=8100 REBOUND_STREAMLIT_PORT=8600 bash scripts/start_app.sh
```

To use an API that is already running (local or remote):

```bash
REBOUND_API_URL=http://127.0.0.1:8000 streamlit run app/rebound_app.py
```

Health check:

```bash
curl http://127.0.0.1:8000/api/health
```

The payload reports availability for Layer 0, Layer 1, Stage 3, Recovery Memory
v1, and Recovery Memory v1.1. Missing result groups are reported as `false` and
render as `unavailable`; the frontend never substitutes placeholder science.

## Pages

| Navigation | File | Source |
| --- | --- | --- |
| REBOUND overview | `app/views/overview.py` | Layer 0 summary + Recovery Memory v1 summary |
| Layer 0 · stress detection | `app/views/layer0.py` | `results/corrected/phase5-v1/consolidated-layer0-selected/` and selected runs |
| Layer 1 · recovery dynamics | `app/views/layer1.py` | `results/corrected/layer1-v2-final/` |
| Stage 3 · fragility regimes | `app/views/stage3.py` | `results/corrected/stage3-v2-final/` |
| Recovery Memory | `app/views/recovery_memory.py` | `results/research_extensions/recovery_memory/implementation_v1{,_1}/` |
| Twin Event Inspector | `app/pages/2_Twin_Event_Inspector.py` | Recovery Memory v1 matched pairs and event series |
| Methodology & provenance | `app/views/methodology.py` | manifests and source documents |

`app/rebound_app.py` is the entrypoint and uses `st.navigation`.
`app/pages/1_Corrected_Phase5.py` is retained as a legacy compatibility link to
the Layer 0 summary.

## API endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Service and stage availability |
| `GET /api/basins` | Basin list |
| `GET /api/layer0` | Six-basin Layer 0 summary, selected runs, coverage caveats |
| `GET /api/layer0/{basin}` | Per-basin coverage histogram, missing totals, monthly observations, July LST caveat |
| `GET /api/layer1` | Corrected Layer 1 comparison, SRRI, event aggregate, validation, RDI/RRM facts |
| `GET /api/layer1/{basin}` | Per-basin monthly SRRI and event outcomes |
| `GET /api/stage3` | Fragility summary, cluster selection, curvature metrics |
| `GET /api/comparison` | Cross-stage comparison (existing) |
| `GET /api/manifest` | Existing manifest view |
| `GET /api/provenance` | Dataset roots, selected runs, hashes, exclusions, documents |
| `GET /api/docs/{stage}/{name}` | Staged source documents |
| `GET /api/recovery-memory/v1` | Recovery Memory v1 summary and tables |
| `GET /api/recovery-memory/v1_1` | Recovery Memory v1.1 adjudication tables |
| `GET /api/recovery-memory/pairs` | Matched pairs for the Twin Event Inspector |
| `GET /api/recovery-memory/pairs/{pair_id}` | Pair metadata and observed event series |
| `GET /api/recovery-memory/docs/{name}` | Recovery Memory v1 documents |

The server is a standard-library `ThreadingHTTPServer`; no web framework is
required. The frontend uses `requests`, which is declared in `pyproject.toml`.

## Coverage and claim guardrails

- Mahanadi is always labelled a **1,102-grid limited-AOI pilot**, never
  full-basin coverage.
- Kaveri's 8 soil-moisture-incomplete grids are excluded from complete-case
  Layer 1/Stage 3 processing, never imputed.
- Godavari July LST partial coverage is stated as unknown, never filled.
- Layer 1 presents direction-aware RDI/RRM outputs and distinguishes
  instantaneous debt, cumulative event debt, and failure. Unassessable events
  are never counted as success or failure.
- Stage 3 clustering is described as descriptive structure, not an ecological
  mechanism; unknown in-window SRRI stays NaN.
- Recovery Memory presents the actual eligibility flow, the eight patterns, the
  within-grid/between-grid/all-pairs designs separately, the M0–M3 ladder, grid
  bootstrap intervals, and robustness/placebos with associational language.
- AFRI is deferred. SSS and cross-basin AUC are not presented as validated
  headline results. These exclusions are stated once on the Methodology page and
  are not rendered as scientific panels.

## Tests

```bash
.venv/bin/python -m pytest tests/test_research_frontend.py -q
.venv/bin/python -m pytest -q
```

`tests/test_research_frontend.py` exercises the new store functions and API
routes against the real outputs, checks the forbidden-token guardrails, and
renders every page through Streamlit's `AppTest` against a live local API.
