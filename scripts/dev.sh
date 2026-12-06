#!/usr/bin/env bash
# Start backend (:8000) and frontend (:5173); Ctrl+C stops both.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
trap 'kill 0' EXIT INT TERM
(cd "$ROOT/backend" && uv run uvicorn app.main:app --reload --port 8000) &
(cd "$ROOT/frontend" && npm run dev) &
echo "Clause & Effect → http://localhost:5173  (API docs: http://localhost:8000/docs)"
wait
