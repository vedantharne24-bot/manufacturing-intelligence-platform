"""Signing key and first-administrator code. Environment values win; otherwise the key lives in the database, shared by all instances."""
import hashlib
import hmac
import logging
import secrets

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..models.tables import Setting, User
from .config import settings

log = logging.getLogger("mip")


def ensure_keys(db):
    if not settings.secret_key:
        if not db.get(Setting, "signing_key"):
            db.add(Setting(key="signing_key", value={"key": secrets.token_urlsafe(48)}))
            try:
                db.commit()
            except IntegrityError:          # another instance created it first
                db.rollback()
        db.expire_all()
        settings.secret_key = db.get(Setting, "signing_key").value["key"]
    if settings.environment == "production" and not settings.setup_code:
        d = hmac.new(settings.secret_key.encode(), b"first administrator", hashlib.sha256).hexdigest()[:20]
        settings.setup_code = "-".join(d[i:i + 5] for i in range(0, 20, 5))
    if settings.environment == "production" and not db.scalar(select(func.count(User.id))):
        log.warning("No account exists. Setup code for the administrator account: %s", settings.setup_code)
