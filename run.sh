#!/usr/bin/env bash
# GoldenRoute: ./run.sh (build + serve on :8000)   ./run.sh dev (Vite on :5173 + Uvicorn --reload)
set -euo pipefail
cd "$(dirname "$0")"
if [ -x .venv/Scripts/python ]; then PY=.venv/Scripts/python; else PY=.venv/bin/python; fi
if [ ! -x "$PY" ]; then
  python3 -m venv .venv 2>/dev/null || python -m venv .venv
  if [ -x .venv/Scripts/python ]; then PY=.venv/Scripts/python; else PY=.venv/bin/python; fi
fi
"$PY" -m pip install -q -r backend/requirements.txt
[ -d frontend/node_modules ] || (cd frontend && npm install --no-audit --no-fund)
if [ "${1:-}" = "dev" ]; then
  (cd frontend && npm run dev) &
  trap 'kill 0' EXIT
  cd backend && "../$PY" -m uvicorn app.main:app --port 8000 --reload
else
  (cd frontend && npm run build)
  cd backend && exec "../$PY" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
fi
