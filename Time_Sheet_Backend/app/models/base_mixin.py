"""Shared SQLAlchemy mixin for Excel-spec Timesheet models."""
from sqlalchemy import BigInteger, Column, DateTime, Integer, SmallInteger, text


# PostgreSQL BIGSERIAL-compatible type with SQLite fallback for local dev/tests.
ID_COLUMN_TYPE = BigInteger().with_variant(Integer, "sqlite")


class TimesheetBase:
    """Common columns required by all spec tables."""

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    status = Column(SmallInteger, nullable=True, server_default=text("1"))
    is_deleted = Column(SmallInteger, nullable=True, server_default=text("0"))
    created_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
