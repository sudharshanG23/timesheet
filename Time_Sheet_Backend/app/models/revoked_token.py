"""Persistent denylist for invalidated JWT access/refresh tokens.

Each row records a single revoked ``jti`` (JWT ID). Rows can be purged once
``expires_at`` passes — at that point the token would fail signature/exp
validation anyway. We keep a small composite index so the lookup performed
on every authenticated request stays fast.
"""
from __future__ import annotations

from sqlalchemy import Column, DateTime, Index, Integer, String

from app.database import Base


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jti = Column(String(64), nullable=False, unique=True, index=True)
    user_id = Column(Integer, nullable=True)
    revoked_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    reason = Column(String(64), nullable=True)

    __table_args__ = (
        Index("ix_revoked_tokens_expires_at", "expires_at"),
    )
