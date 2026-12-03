import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from ..database.session import get_db
from ..models.tables import User
from .config import settings

_ph = PasswordHasher()
oauth = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)
RANK = {"viewer": 0, "engineer": 1, "admin": 2}
_fails: dict[str, deque] = defaultdict(deque)


def hash_password(p): return _ph.hash(p)


def verify_password(p, h):
    try:
        return _ph.verify(h, p)
    except Argon2Error:
        return False


def throttle(key: str):
    """Five failures in ten minutes lock the account key for the rest of the window."""
    q = _fails[key]
    while q and time.time() - q[0] > 600:
        q.popleft()
    if len(q) >= 5:
        raise HTTPException(429, "Too many failed sign-ins. Try again in ten minutes.")


def record_failure(key): _fails[key].append(time.time())


def clear_failures(key): _fails.pop(key, None)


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
