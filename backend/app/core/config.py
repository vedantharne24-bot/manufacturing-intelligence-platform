from pathlib import Path
from typing import Literal
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="MIP_", extra="ignore")
    database_url: str = f"sqlite:///{(ROOT / 'var' / 'mip.db').as_posix()}"   # set to PostgreSQL in production
    secret_key: str = ""
    token_minutes: int = 480
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allow_registration: bool = True
    setup_code: str = ""            # required to create the first (administrator) account when set; mandatory in production
    default_role: Literal["viewer", "engineer"] = "viewer"   # role of new accounts after the first; engineer lets people save work
    environment: str = "development"
    storage_dir: Path = ROOT / "var"
    @field_validator("database_url")
    @classmethod
    def _driver(cls, v):
        """Hosts hand out postgres:// or postgresql:// addresses; SQLAlchemy needs the driver named."""
        for p in ("postgres://", "postgresql://"):
            if v.startswith(p):
                return "postgresql+psycopg://" + v[len(p):]
        return v

    max_upload_mb: int = 25
    frontend_dist: Path = ROOT / "frontend" / "dist"


settings = Settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
if settings.environment == "production" and len(settings.setup_code) < 12:
    raise RuntimeError("MIP_SETUP_CODE (at least 12 characters) must be set in production.")
if not settings.secret_key:
    if settings.environment == "production":
        raise RuntimeError("MIP_SECRET_KEY must be set in production.")
    # Development: a random key kept outside version control so sessions survive restarts.
    import secrets
    f = settings.storage_dir / "dev_secret.key"
    if not f.exists():
        f.write_text(secrets.token_urlsafe(48))
    settings.secret_key = f.read_text().strip()
