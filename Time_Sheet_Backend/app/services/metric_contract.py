"""Canonical metric semantics shared by Tasks, Dashboards, and Reports."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


COMPLETED_STATUS_SLUGS = frozenset({"completed", "done"})
FINAL_STATUS_SLUGS = frozenset({"completed", "done", "cancelled", "archived"})
PENDING_TIMESHEET_STATUSES = frozenset({"pending_approval", "submitted"})

_BILLABLE_PROJECT_TYPES = frozenset(
    {
        "fixed",
        "fixed_cost",
        "fixed_price",
        "hourly",
        "time_material",
        "time_materials",
        "time_and_material",
        "time_and_materials",
        "retainer",
    }
)


def normalize_metric_key(value: Any) -> str:
    """Normalize user/configured labels into stable comparison keys."""

    normalized = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower())
    return normalized.strip("_")


def is_completed_status(value: Any) -> bool:
    return normalize_metric_key(value) in COMPLETED_STATUS_SLUGS


def is_final_status(value: Any) -> bool:
    return normalize_metric_key(value) in FINAL_STATUS_SLUGS


def is_pending_timesheet_status(value: Any) -> bool:
    return normalize_metric_key(value) in PENDING_TIMESHEET_STATUSES


def is_project_billable(project: Any) -> bool:
    return normalize_metric_key(getattr(project, "billing_type", None)) in _BILLABLE_PROJECT_TYPES


def is_record_billable(project: Any, explicit: Any | None = None) -> bool:
    """Project eligibility is required; an explicit source flag may opt out."""

    if not is_project_billable(project):
        return False
    return True if explicit is None else bool(explicit)


def round_hours(value: Any) -> float:
    return float(Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def round_money(value: Any) -> float:
    return float(Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def organization_timezone(current_user: Any) -> ZoneInfo:
    organization = getattr(current_user, "organization", None)
    timezone_name = getattr(organization, "timezone", None) or "UTC"
    try:
        return ZoneInfo(str(timezone_name))
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def organization_now(current_user: Any) -> datetime:
    return datetime.now(timezone.utc).astimezone(organization_timezone(current_user))


def organization_today(current_user: Any) -> date:
    return organization_now(current_user).date()


def organization_local_date(value: date | datetime | None, current_user: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        aware_value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
        return aware_value.astimezone(organization_timezone(current_user)).date()
    return value


def utc_naive_bounds_for_local_dates(start: date, end: date, current_user: Any) -> tuple[datetime, datetime]:
    """Return half-open UTC-naive bounds for organization-local calendar dates."""

    tz = organization_timezone(current_user)
    start_local = datetime.combine(start, time.min, tzinfo=tz)
    end_local = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )
