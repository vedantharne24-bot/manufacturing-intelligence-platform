"""Back up the database and uploaded files to var/backups.   python scripts/backup.py
SQLite uses its online backup; PostgreSQL needs pg_dump on PATH."""
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.core.config import settings

out = settings.storage_dir / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S")
out.mkdir(parents=True)
url = settings.database_url
if url.startswith("sqlite"):
    src, dst = sqlite3.connect(url.split("///", 1)[1]), sqlite3.connect(out / "mip.db")
    src.backup(dst); dst.close(); src.close()
else:
    from sqlalchemy.engine import make_url
    u = make_url(url)
    subprocess.run(["pg_dump", "-Fc", "-h", u.host, "-p", str(u.port or 5432), "-U", u.username, "-f", str(out / "mip.dump"), u.database], check=True, env={**os.environ, "PGPASSWORD": u.password or ""})
if (settings.storage_dir / "cad").exists():
    shutil.copytree(settings.storage_dir / "cad", out / "cad")
print("Backup written to", out)
