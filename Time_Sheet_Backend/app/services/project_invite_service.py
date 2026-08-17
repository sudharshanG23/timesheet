"""Helpers for project invitation lifecycle."""
from __future__ import annotations

import hashlib
import secrets
import re
from datetime import datetime, timedelta

from app.config import get_settings

PROJECT_INVITE_STATUSES = {"pending", "accepted", "expired", "cancelled"}
PROJECT_INVITE_EXPIRY_DAYS = 7
PROJECT_INVITE_PATH_RE = re.compile(r"^/invite/project/(?P<code>[^/?#]+)$")


def normalize_invite_email(email: str) -> str:
    return (email or "").strip().lower()


def hash_project_invitation_code(raw_code: str) -> str:
    return hashlib.sha256((raw_code or "").encode("utf-8")).hexdigest()


def generate_project_invitation_token() -> tuple[str, str]:
    raw_code = secrets.token_urlsafe(32)
    return raw_code, hash_project_invitation_code(raw_code)


def project_invitation_expiry(now: datetime | None = None) -> datetime:
    issued_at = now or datetime.utcnow()
    return issued_at + timedelta(days=PROJECT_INVITE_EXPIRY_DAYS)


def build_project_invitation_url(raw_code: str) -> str:
    settings = get_settings()
    return f"{settings.frontend_base_url.rstrip('/')}/invite/project/{raw_code}"


def mark_project_invite_expired(invite, now: datetime | None = None) -> bool:
    current_time = now or datetime.utcnow()
    if invite.status == "pending" and invite.expire_date <= current_time:
        invite.status = "expired"
        invite.updated_at = current_time
        return True
    return False


def extract_project_invitation_code(next_path: str | None) -> str | None:
    if not next_path:
        return None
    match = PROJECT_INVITE_PATH_RE.match(next_path.strip())
    if not match:
        return None
    return match.group("code")
