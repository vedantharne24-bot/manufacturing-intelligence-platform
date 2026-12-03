"""Vercel entry point. Instances have no start-up phase we can rely on, so the database is prepared on first import."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("MIP_STORAGE_DIR", "/tmp/mip")        # the only writable place on Vercel
os.environ.setdefault("MIP_MAX_UPLOAD_MB", "4")             # Vercel rejects larger request bodies
os.environ.setdefault("MIP_ENVIRONMENT", "production")

from backend.app.main import app, prepare  # noqa: E402

prepare()
