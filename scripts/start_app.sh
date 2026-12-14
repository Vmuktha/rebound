#!/usr/bin/env bash
# Start the REBOUND read-only API and Streamlit research frontend.
#
# Single documented command:
#   bash scripts/start_app.sh
#
# Optional overrides:
#   REBOUND_API_PORT=8000
#   REBOUND_STREAMLIT_PORT=8501
#   REBOUND_API_URL=http://127.0.0.1:8000   # use an existing/remote API
#   PYTHON=/path/to/python
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
API_PORT="${REBOUND_API_PORT:-${1:-8000}}"
STREAMLIT_PORT="${REBOUND_STREAMLIT_PORT:-${2:-8501}}"
API_HOST="127.0.0.1"
API_URL="${REBOUND_API_URL:-http://${API_HOST}:${API_PORT}}"

if [[ ! -x "$PYTHON" ]]; then
  echo "Python interpreter not found at $PYTHON" >&2
  echo "Create the environment or set PYTHON to a valid interpreter." >&2
  exit 1
fi

health_ok() {
  "$PYTHON" - "$1" <<'PY'
import json
import sys
import urllib.request

url = sys.argv[1].rstrip("/") + "/api/health"
try:
    with urllib.request.urlopen(url, timeout=2) as response:
        payload = json.loads(response.read())
    if response.status == 200 and payload.get("service") == "rebound-api":
        print(json.dumps(payload.get("stages", {}), sort_keys=True))
        sys.exit(0)
except Exception:
    sys.exit(1)
sys.exit(1)
PY
}

API_PID=""
cleanup() {
  if [[ -n "$API_PID" ]]; then
    echo "Stopping REBOUND API (pid ${API_PID})..."
    kill "$API_PID" 2>/dev/null || true
    wait "$API_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "REBOUND startup"
echo "  project:       $ROOT"
echo "  python:        $PYTHON"
echo "  API URL:       $API_URL"
echo "  Streamlit:     http://127.0.0.1:${STREAMLIT_PORT}"

if health_ok "$API_URL" >/dev/null 2>&1; then
  echo "  API status:    already healthy; reusing it"
else
  echo "  API status:    starting local API on port ${API_PORT}"
  "$PYTHON" -m rebound.api.server --host "$API_HOST" --port "$API_PORT" &
  API_PID=$!

  READY=0
  for _ in $(seq 1 40); do
    if health_ok "$API_URL" >/dev/null 2>&1; then
      READY=1
      break
    fi
    sleep 0.5
  done
  if [[ "$READY" -ne 1 ]]; then
    echo "The REBOUND API did not become healthy at ${API_URL}." >&2
    echo "Check that port ${API_PORT} is free and try again." >&2
    exit 1
  fi
  echo "  API status:    healthy"
fi

echo "  stages:        $(health_ok "$API_URL" 2>/dev/null || echo '{}')"

echo "Starting Streamlit..."
echo "Open http://127.0.0.1:${STREAMLIT_PORT} in your browser."
REBOUND_API_URL="$API_URL" \
  "$PYTHON" -m streamlit run app/rebound_app.py \
    --server.port "$STREAMLIT_PORT" \
    --server.headless true \
    --browser.gatherUsageStats false
