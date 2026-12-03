import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from alembic import context
from backend.app.database.session import Base, engine
from backend.app.models import tables  # noqa: F401  registers the models

with engine.connect() as c:
    context.configure(connection=c, target_metadata=Base.metadata, render_as_batch=engine.dialect.name == "sqlite")
    with context.begin_transaction():
        if engine.dialect.name == "postgresql":        # several instances may start at once
            from sqlalchemy import text
            c.execute(text("SELECT pg_advisory_xact_lock(724001)"))
        context.run_migrations()
