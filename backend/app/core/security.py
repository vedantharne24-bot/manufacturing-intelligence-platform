import re
import time
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from ..database.session import get_db
from ..models.tables import FailedSignIn, User
from .config import settings

_ph = PasswordHasher()
oauth = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
RANK = {"viewer": 0, "engineer": 1, "admin": 2}


def hash_password(p): return _ph.hash(p)


def verify_password(p, h):
    try:
        return _ph.verify(h, p)
    except Argon2Error:
        return False


def throttle(db: Session, key: str):
    """Five failures in ten minutes lock the key until the window passes."""
    n = db.scalar(select(func.count(FailedSignIn.id)).where(FailedSignIn.key == key, FailedSignIn.at > time.time() - 600))
    if n >= 5:
        raise HTTPException(429, "Too many failed sign-ins. Try again in ten minutes.")


def record_failure(db: Session, key: str):
    db.execute(delete(FailedSignIn).where(FailedSignIn.at < time.time() - 600))
    db.add(FailedSignIn(key=key[:200], at=time.time())); db.commit()


def clear_failures(db: Session, key: str):
    db.execute(delete(FailedSignIn).where(FailedSignIn.key == key)); db.commit()


def create_token(u: User):
    return jwt.encode({"sub": str(u.id), "role": u.role, "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.token_minutes)}, settings.secret_key, "HS256")


def current_user(token: str = Depends(oauth), db: Session = Depends(get_db)) -> User:
    err = HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise err
    try:
        uid = int(jwt.decode(token, settings.secret_key, ["HS256"])["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise err
    u = db.get(User, uid)
    if not u or not u.active:
        raise err
    return u


def require(role: str):
    def dep(u: User = Depends(current_user)):
        if RANK[u.role] < RANK[role]:
            raise HTTPException(403, f"This action needs the {role} role.")
        return u
    return dep


def clean_code(text: str) -> str:
    """Accept a generated code pasted with surrounding words, spaces or capitals; leave any other code as typed."""
    m = re.search(r"[0-9a-f]{5}(?:-[0-9a-f]{5}){3}", text.lower())
    return m.group(0) if m else text.strip()
