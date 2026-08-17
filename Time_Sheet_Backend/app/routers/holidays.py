"""Holiday CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Holiday, User
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    get_record_or_404,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import HolidayCreate, HolidayResponse, HolidayUpdate, PaginatedResponse
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "holiday"
DUPLICATE_HOLIDAY_MESSAGE = "holiday with this name already exists"


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    normalized = _make_slug(name)
    q = org_scoped_query(db, Holiday).filter(
        func.lower(func.trim(Holiday.name)) == normalized
    )
    if exclude_id is not None:
        q = q.filter(Holiday.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_HOLIDAY_MESSAGE)


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base_slug = _slugify(name) or SLUG_FALLBACK
    candidate = base_slug
    suffix = 1
    while True:
        q = org_scoped_query(db, Holiday).filter(Holiday.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Holiday.id != exclude_id)
        if not q.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base_slug[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
        suffix += 1


_HOLIDAY_SORT_FIELDS = {
    "name": Holiday.name,
    "date": Holiday.date,
    "status": Holiday.status,
    "created_at": Holiday.created_at,
    "id": Holiday.id,
}


@router.get("", response_model=PaginatedResponse[HolidayResponse])
def list_holidays(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("holiday.view"),
):
    q = org_scoped_query(db, Holiday)
    if search:
        q = q.filter(Holiday.name.ilike(f"%{search}%"))
    q = apply_sort(q, sort_by, sort_order, _HOLIDAY_SORT_FIELDS)
    return paginate_query(q, page, page_size)


@router.get("/{holiday_id}", response_model=HolidayResponse)
def get_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("holiday.view"),
):
    return get_record_or_404(db, Holiday, holiday_id)


@router.post("", response_model=HolidayResponse, status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("holiday.create"),
):
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)
    holiday = Holiday(organization_id=current_org_id(), **values)
    set_create_timestamps(holiday)
    db.add(holiday)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_HOLIDAY_MESSAGE) from None
    db.refresh(holiday)
    return holiday


@router.put("/{holiday_id}", response_model=HolidayResponse)
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("holiday.edit"),
):
    holiday = get_record_or_404(db, Holiday, holiday_id)
    updates = payload.model_dump(exclude_unset=True)
    if payload.name is not None:
        _assert_name_unique(db, payload.name, exclude_id=holiday_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=holiday_id)
    apply_model_updates(holiday, updates)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_HOLIDAY_MESSAGE) from None
    db.refresh(holiday)
    return holiday


@router.delete("/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("holiday.delete"),
):
    holiday = get_record_or_404(db, Holiday, holiday_id)
    soft_delete(db, holiday)
