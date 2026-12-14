"""Dependency-free HTTP API for the refreshed REBOUND research outputs.

Run with ``python -m rebound.api.server --port 8000``. FastAPI/Flask are not
installed in this environment, so the API is implemented on the Python standard
library only. It serves the actual Stage 3/4/5 machine-readable outputs and
never recomputes or fabricates science.
"""

from __future__ import annotations

import argparse
import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from rebound.api import store

ENDPOINTS = [
    "/api/health",
    "/api/basins",
    "/api/basins/{basin}/summary",
    "/api/basins/{basin}/grid-features",
    "/api/basins/{basin}/fragility-surface",
    "/api/basins/{basin}/clusters",
    "/api/basins/{basin}/validation",
    "/api/basins/{basin}/intervention",
    "/api/basins/{basin}/timeseries",
    "/api/layer0",
    "/api/layer0/{basin}",
    "/api/layer1",
    "/api/layer1/{basin}",
    "/api/stage3",
    "/api/comparison",
    "/api/manifest",
    "/api/provenance",
    "/api/docs/{stage}/{name}",
    "/api/recovery-memory/summary",
    "/api/recovery-memory/v1",
    "/api/recovery-memory/v1_1",
    "/api/recovery-memory/pairs",
    "/api/recovery-memory/pairs/{pair_id}",
    "/api/recovery-memory/docs/{name}",
]


def _sanitize(value):
    """Recursively convert non-finite floats to JSON null."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    return value


class Handler(BaseHTTPRequestHandler):
    server_version = "REBOUND-API/1.0"

    def log_message(self, fmt: str, *args) -> None:  # quieter default logging
        print(f"[api] {self.address_string()} {fmt % args}")

    def _send(self, status: int, payload: object) -> None:
        body = json.dumps(_sanitize(payload), allow_nan=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, message: str) -> None:
        self._send(status, {"error": message, "status": status})

    def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        query = parse_qs(parsed.query)
        try:
            payload = self.route(parts, query)
        except KeyError as exc:
            self._error(404, str(exc).strip("'"))
            return
        except FileNotFoundError as exc:
            self._error(503, str(exc))
            return
        except ValueError as exc:
            self._error(400, str(exc))
            return
        except Exception as exc:  # pragma: no cover - defensive
            self._error(500, f"internal error: {exc}")
            return
        self._send(200, payload)

    def route(self, parts: list[str], query: dict[str, list[str]]) -> object:
        if parts == ["api", "health"]:
            return store.health()
        if parts == ["api", "basins"]:
            return {"basins": store.list_basins()}
        if parts == ["api", "layer0"]:
            return store.layer0_summary()
        if parts == ["api", "layer1"]:
            return store.layer1_summary()
        if parts == ["api", "stage3"]:
            return store.stage3_summary()
        if parts == ["api", "comparison"]:
            return {"comparison": store.comparison()}
        if parts == ["api", "manifest"]:
            return store.manifests()
        if parts == ["api", "provenance"]:
            return store.provenance()
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "docs":
            return {"stage": parts[2], "name": parts[3], "markdown": store.provenance_document(parts[2], parts[3])}
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "layer0":
            return store.layer0_basin(parts[2])
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "layer1":
            return store.layer1_basin(parts[2])
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "docs":
            return {"name": parts[2], "markdown": store.document(parts[2])}
        if len(parts) >= 2 and parts[0] == "api" and parts[1] == "recovery-memory":
            if len(parts) == 3 and parts[2] == "summary":
                return store.recovery_memory_summary()
            if len(parts) == 3 and parts[2] == "v1":
                return store.recovery_memory_summary()
            if len(parts) == 3 and parts[2] == "v1_1":
                return store.recovery_memory_v1_1()
            if len(parts) == 3 and parts[2] == "pairs":
                basin = query.get("basin", [None])[0]
                set_name = query.get("set", [None])[0]
                limit_raw = query.get("limit", ["100"])[0]
                limit = int(limit_raw) if limit_raw.lower() not in ("all", "0") else None
                return store.recovery_memory_pairs(basin=basin, set_name=set_name, limit=limit)
            if len(parts) == 4 and parts[2] == "pairs":
                return store.recovery_memory_pair(parts[3])
            if len(parts) == 4 and parts[2] == "docs":
                return {"name": parts[3], "markdown": store.recovery_memory_document(parts[3])}
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "basins":
            basin, action = parts[2], parts[3]
            if action == "summary":
                return store.basin_summary(basin)
            if action == "grid-features":
                limit_raw = query.get("limit", ["500"])[0]
                limit = int(limit_raw) if limit_raw.lower() not in ("all", "0") else None
                sort = query.get("sort", ["afri"])[0]
                return store.grid_features(basin, limit=limit, sort=sort)
            if action == "fragility-surface":
                return store.fragility_surface(basin)
            if action == "clusters":
                return store.clusters(basin)
            if action == "validation":
                return store.validation(basin)
            if action == "intervention":
                return store.intervention(basin)
            if action == "timeseries":
                return store.timeseries(basin)
        raise KeyError(f"Unknown endpoint: {'/'.join(parts)}")


def build_server(host: str, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> int:
    parser = argparse.ArgumentParser(description="REBOUND read-only research API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = build_server(args.host, args.port)
    print(f"REBOUND API listening on http://{args.host}:{args.port}")
    print("Endpoints:")
    for endpoint in ENDPOINTS:
        print(f"  {endpoint}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down REBOUND API")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
