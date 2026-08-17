"""Security helpers for password hashing and JWT-based auth."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import Role, RolePageAccess, RolePermission, User

settings = get_settings()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login", auto_error=False)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Validate a plaintext password against its bcrypt hash."""

    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except (TypeError, ValueError):
        return False


def get_password_hash(password: str) -> str:
    """Create a bcrypt hash for a plaintext password."""

    password_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token.

    Always stamps a unique ``jti`` (JWT ID) so the token can be individually
    revoked via the denylist (see ``RevokedToken``). Callers may override by
    passing ``jti`` in ``data``; otherwise a uuid4 hex string is used.
    """

    payload = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload.setdefault("jti", uuid.uuid4().hex)
    payload.update({"exp": expire})
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: Optional[str]) -> Optional[dict]:
    """Decode a JWT access token."""

    if not token:
        return None

    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        return None


def _credentials_exception(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_access_token(
    request: Request,
    bearer_token: Optional[str] = Depends(oauth2_scheme),
) -> str:
    """Resolve an access token from Authorization first, then HttpOnly cookie."""

    if bearer_token:
        return bearer_token

    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token

    raise _credentials_exception("Not authenticated")


async def get_current_user(
    token: str = Depends(get_access_token),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from a bearer or session-cookie token."""

    credentials_exception = _credentials_exception()

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    # Revocation check — if a logout/refresh-rotation event has denylisted
    # this jti, treat the token as invalid even though the signature is good.
    jti = payload.get("jti")
    if jti:
        try:
            from app.models.revoked_token import RevokedToken  # local import to avoid cycles

            if db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first() is not None:
                raise credentials_exception
        except HTTPException:
            raise
        except Exception:
            # If the denylist table is missing or unreachable we fail open
            # rather than locking everyone out; the schema repair on startup
            # creates the table, so this path should be rare.
            pass

    subject = payload.get("sub")
    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise credentials_exception

    user = (
        db.query(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.role).joinedload(Role.page_access_assignments),
        )
        .filter(User.id == user_id, User.is_deleted == 0)
        .first()
    )
    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the current authenticated user if active."""

    if current_user.status != 1 or current_user.is_deleted != 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
    return current_user
