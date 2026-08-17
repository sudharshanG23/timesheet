"""Helpers for tracking the current organization id during a request."""
from __future__ import annotations

from contextvars import ContextVar, Token

from fastapi import HTTPException, status

_current_org_id: ContextVar[int | None] = ContextVar("current_org_id", default=None)


def set_current_organization_id(org_id: int | None) -> Token:
    """Store the request-scoped organization id and return the reset token."""
    return _current_org_id.set(org_id)


def reset_current_organization_id(token: Token) -> None:
    """Reset the request-scoped organization id to its previous value."""
    _current_org_id.reset(token)


def get_current_organization_id() -> int:
    """Return the request-scoped organization id.

    Raises HTTP 401 if no organization context has been set — this prevents
    cross-tenant data leakage that previously occurred when defaulting to org 1.
    """
    org_id = _current_org_id.get()
    if org_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Organization context not available. Please re-authenticate.",
        )
    return int(org_id)
