import logging
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # makes the shared `ml` package importable

from alembic import command
from alembic.config import Config
from sqlalchemy.exc import IntegrityError
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import api
from .core.config import settings
from .core.keys import ensure_keys
from .database.seed import seed
from .database.session import SessionLocal
from .processes.base import ProcessInputError
from .services.cad import CadError
from .services.ml_service import ModelUnavailable

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("mip")


def migrate():
    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(cfg, "head")


def prepare():
    """Migrate and seed. Safe when several instances start together."""
    migrate()
    with SessionLocal() as db:
        try:
            seed(db)
        except IntegrityError:          # another instance seeded first
            db.rollback()
        ensure_keys(db)


@asynccontextmanager
async def lifespan(_):
    prepare()
    yield


app = FastAPI(title="Manufacturing Intelligence Platform API", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def headers(request: Request, call_next):
    t = time.perf_counter()
    r = await call_next(request)
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"})
    if request.url.path.startswith("/api"):
        log.info("%s %s %s %.0fms", request.method, request.url.path, r.status_code, (time.perf_counter() - t) * 1000)
    return r


@app.exception_handler(ProcessInputError)
async def _pe(_, e): return JSONResponse({"detail": {"errors": e.errors}}, 422)


@app.exception_handler(ModelUnavailable)
async def _mu(_, e): return JSONResponse({"detail": str(e)}, 404)


@app.exception_handler(CadError)
async def _ce(_, e): return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(ValueError)
async def _ve(_, e): return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(Exception)
async def _ex(request, e):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse({"detail": "Internal error. The details are in the server log."}, 500)


app.include_router(api)
if settings.frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=settings.frontend_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api"):
            raise HTTPException(404, "Not found.")
        f = (settings.frontend_dist / path).resolve()
        return FileResponse(f if path and f.is_file() and f.is_relative_to(settings.frontend_dist.resolve()) else settings.frontend_dist / "index.html")
