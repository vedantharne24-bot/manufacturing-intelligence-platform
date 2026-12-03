import os
from sqlalchemy import create_engine, event
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from ..core.config import settings

_sqlite = settings.database_url.startswith("sqlite")
_args = {"check_same_thread": False} if _sqlite else {"prepare_threshold": None}     # poolers such as Neon's do not keep prepared statements
_pool = {"poolclass": NullPool} if os.environ.get("VERCEL") else {"pool_pre_ping": True}
engine = create_engine(settings.database_url, connect_args=_args, **_pool)
if _sqlite:
    @event.listens_for(engine, "connect")
    def _fk(c, _): c.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
