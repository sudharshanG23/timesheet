"""Org Settings key-value CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import OrgSetting, User
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    get_record_or_404,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import OrgSettingCreate, OrgSettingResponse, OrgSettingUpdate, PaginatedResponse
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete
from app.services.permission_service import require_permission

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "setting"
DUPLICATE_MESSAGE = "setting with this key already exists"


def _make_slug(key: str) -> str:
    return re.sub(r"\s+", " ", key.strip()).lower()


def _assert_key_unique(db: Session, key: str, exclude_id: int | None = None) -> None:
    normalized = _make_slug(key)
    q = org_scoped_query(db, OrgSetting).filter(
        func.lower(func.trim(OrgSetting.key)) == normalized
    )
    if exclude_id is not None:
        q = q.filter(OrgSetting.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE)


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _generate_unique_slug(db: Session, key: str, exclude_id: int | None = None) -> str:
    base_slug = _slugify(key) or SLUG_FALLBACK
    candidate = base_slug
    suffix = 1
    while True:
        q = org_scoped_query(db, OrgSetting).filter(OrgSetting.slug == candidate)
        if exclude_id is not None:
            q = q.filter(OrgSetting.id != exclude_id)
        if not q.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base_slug[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
        suffix += 1


_SORT_FIELDS = {
    "key": OrgSetting.key,
    "status": OrgSetting.status,
    "created_at": OrgSetting.created_at,
    "id": OrgSetting.id,
}


@router.get("", response_model=PaginatedResponse[OrgSettingResponse])
def list_org_settings(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("key"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.view"),
):
    q = org_scoped_query(db, OrgSetting)
    if search:
        q = q.filter(
            OrgSetting.key.ilike(f"%{search}%") | OrgSetting.value.ilike(f"%{search}%")
        )
    q = apply_sort(q, sort_by, sort_order, _SORT_FIELDS)
    return paginate_query(q, page, page_size)


@router.get("/{setting_id}", response_model=OrgSettingResponse)
def get_org_setting(
    setting_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.view"),
):
    return get_record_or_404(db, OrgSetting, setting_id)


@router.post("", response_model=OrgSettingResponse, status_code=status.HTTP_201_CREATED)
def create_org_setting(
    payload: OrgSettingCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    _assert_key_unique(db, payload.key)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.key)
    setting = OrgSetting(organization_id=current_org_id(), **values)
    set_create_timestamps(setting)
    db.add(setting)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(setting)
    return setting


@router.put("/{setting_id}", response_model=OrgSettingResponse)
def update_org_setting(
    setting_id: int,
    payload: OrgSettingUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    setting = get_record_or_404(db, OrgSetting, setting_id)
    updates = payload.model_dump(exclude_unset=True)
    if payload.key is not None:
        _assert_key_unique(db, payload.key, exclude_id=setting_id)
        updates["slug"] = _generate_unique_slug(db, payload.key, exclude_id=setting_id)
    apply_model_updates(setting, updates)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(setting)
    return setting


@router.delete("/{setting_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_org_setting(
    setting_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("settings.edit"),
):
    setting = get_record_or_404(db, OrgSetting, setting_id)
    soft_delete(db, setting)
