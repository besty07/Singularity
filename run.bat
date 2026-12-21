@echo off
REM GoldenRoute: run.bat (build + serve on :8000)   run.bat dev (Vite :5173 + Uvicorn --reload)
cd /d %~dp0
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python -m pip install -q -r backend\requirements.txt
if not exist frontend\node_modules ( pushd frontend & call npm install --no-audit --no-fund & popd )
if /i "%1"=="dev" (
  start "vite" cmd /c "cd frontend && npm run dev"
  cd backend && ..\.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
) else (
  pushd frontend & call npm run build & popd
  cd backend && ..\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
)
