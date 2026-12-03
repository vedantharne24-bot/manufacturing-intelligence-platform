# Manufacturing Intelligence Platform

Time, cost and energy estimation for twelve manufacturing processes. Engineering equations produce every quoted figure; models trained on documented, measured data cross-check them where such data exists.

## Run

Python 3.12 and Node 20 or newer.

    .\run.ps1

Open http://localhost:8000. The first account you create becomes the administrator. There is no default password. API documentation: http://localhost:8000/api/docs

Linux or macOS: `python -m venv .venv && .venv/bin/pip install -r backend/requirements.lock`, `cd frontend && npm ci --legacy-peer-deps && npm run build`, then `.venv/bin/uvicorn backend.app.main:app`.

Docker with PostgreSQL: copy `.env.example` to `.env`, fill in `MIP_SECRET_KEY`, `MIP_SETUP_CODE` and `POSTGRES_PASSWORD`, then `docker compose up --build`.

Frontend development: start the API as above, then `cd frontend && npm run dev`.

## Test

    .venv\Scripts\python -m pip install -r backend\requirements-dev.txt
    .venv\Scripts\python -X utf8 -m pytest
    cd frontend; npm test; npm run build; npx playwright install chromium; npm run e2e

Set `MIP_TEST_DATABASE_URL` to run pytest against an empty PostgreSQL database.

## Retrain

    .venv\Scripts\python -X utf8 -m ml.training.train            # all, or name model ids
    .venv\Scripts\python -X utf8 -m ml.data_ingestion.document   # regenerate dataset documentation
    .venv\Scripts\mlflow ui --backend-store-uri sqlite:///ml/model_registry/mlflow.db

Raw data is not in version control. Sources and checksums are in `data/documentation`.

## Back up

    .venv\Scripts\python scripts\backup.py

Free hosting: `docs/DEPLOY_VERCEL.md`. Training needs `backend/requirements-train.txt` as well.

See `docs/ARCHITECTURE.md`, `docs/MODELS.md` and `docs/LIMITATIONS.md`.
