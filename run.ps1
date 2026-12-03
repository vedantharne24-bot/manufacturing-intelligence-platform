# Builds the frontend if needed and starts the platform on http://localhost:8000
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { python -m venv .venv; .venv\Scripts\python -m pip install -r backend\requirements.lock }
if (-not (Test-Path frontend\dist)) { Push-Location frontend; if (-not (Test-Path node_modules)) { npm ci --legacy-peer-deps }; npm run build; Pop-Location }
.venv\Scripts\python -X utf8 -m uvicorn backend.app.main:app --port 8000
