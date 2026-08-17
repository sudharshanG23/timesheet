"""Managed Epic CRUD router."""
import re
import unicodedata
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ManagedEpic, Project, User
from app.routers._common import (
    apply_sort,
    current_org_id,
    enrich_epic,
    paginate_query,
)
from app.schemas import EpicCreate, EpicResponse, EpicUpdate, PaginatedResponse
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.role_guards import (
    apply_assigned_project_scope,
    apply_project_feature_scope,
    apply_project_setup_scope,
    can_manage_project_setup,
    require_project_feature,
)
from app.utils.soft_delete import soft_delete

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "epic"
DUPLICATE_MESSAGE = "epic with this name already exists in the project"


def _normalize_status(value: object | None) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in {"", "1", "active", "open", "in_progress"}:
        return "active"
    if normalized in {"0", "inactive", "completed", "cancelled", "canceled", "closed"}:
        return "inactive"
    return normalized or "active"


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _generate_unique_slug(db: Session, name: str, project_id: int, exclude_id=None) -> str:
    base_slug = _slugify(name) or SLUG_FALLBACK
    candidate = base_slug
    suffix = 1
    while True:
        q = db.query(ManagedEpic).filter(
            ManagedEpic.project_id == project_id,
            ManagedEpic.slug == candidate,
            ManagedEpic.is_deleted == 0,
        )
        if exclude_id is not None:
            q = q.filter(ManagedEpic.id != str(exclude_id))
        if not q.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base_slug[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, project_id: int, exclude_id=None) -> None:
    normalized = name.strip().lower()
    q = db.query(ManagedEpic).filter(
        ManagedEpic.project_id == project_id,
        ManagedEpic.is_deleted == 0,
        func.lower(func.trim(ManagedEpic.name)) == normalized,
    )
    if exclude_id is not None:
        q = q.filter(ManagedEpic.id != str(exclude_id))
    if q.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE)


def _get_project_or_400(db: Session, project_id: int) -> Project:
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.organization_id == current_org_id(),
        Project.is_deleted == 0,
    ).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")
    return project


def _get_manageable_project_or_403(db: Session, project_id: int, current_user: User) -> Project:
    project = _get_project_or_400(db, project_id)
    if not can_manage_project_setup(db, project, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project admin access required")
    return project


def _epic_query(db: Session):
    """Org-scope epics via project join, excluding soft-deleted epics."""
    return (
        db.query(ManagedEpic)
        .join(Project, ManagedEpic.project_id == Project.id)
        .filter(
            Project.organization_id == current_org_id(),
            Project.is_deleted == 0,
            ManagedEpic.is_deleted == 0,
        )
        .options(joinedload(ManagedEpic.project), joinedload(ManagedEpic.sprint))
    )


def _get_epic_or_404(db: Session, epic_id: str) -> ManagedEpic:
    epic = _epic_query(db).filter(ManagedEpic.id == epic_id).first()
    if epic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Epic not found")
    return epic


_SORT_FIELDS = {
    "name": ManagedEpic.name,
    "status": ManagedEpic.status,
    "start_date": ManagedEpic.start_date,
    "target_date": ManagedEpic.target_date,
    "created_at": ManagedEpic.created_at,
    "id": ManagedEpic.id,
}


@router.get("", response_model=PaginatedResponse[EpicResponse])
def list_epics(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    project_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("epic.view"),
):
    q = _epic_query(db)
    q = apply_assigned_project_scope(q, Project, current_user)
    q = apply_project_feature_scope(q, Project, current_user, "epic")
    if search:
        q = q.filter(ManagedEpic.name.ilike(f"%{search}%"))
    if project_id is not None:
        require_project_feature(db, project_id, "epic", current_user)
        q = q.filter(ManagedEpic.project_id == project_id)
    q = apply_sort(q, sort_by, sort_order, _SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_epic(e) for e in result["items"]]
    return result


@router.get("/{epic_id}", response_model=EpicResponse)
def get_epic(
    epic_id: str,
    db: Session = Depends(get_db),
    current_user: User = require_permission("epic.view"),
):
    epic = apply_assigned_project_scope(_epic_query(db), Project, current_user).filter(ManagedEpic.id == epic_id).first()
    if epic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Epic not found")
    require_project_feature(db, epic.project_id, "epic", current_user)
    return enrich_epic(epic)


@router.post("", response_model=EpicResponse, status_code=status.HTTP_201_CREATED)
def create_epic(
    payload: EpicCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("epic.create"),
):
    _get_manageable_project_or_403(db, payload.project_id, current_user)
    require_project_feature(db, payload.project_id, "epic", current_user)
    _assert_name_unique(db, payload.name, payload.project_id)
    values = payload.model_dump()
    if values.get("target_date") is None and values.get("end_date") is not None:
        values["target_date"] = values["end_date"]
    values["status"] = _normalize_status(values.get("status"))
    # Remove fields that don't exist in the DB epics table
    for field in ("end_date", "is_deleted", "deleted_at"):
        values.pop(field, None)
    values["id"] = str(uuid.uuid4())
    epic = ManagedEpic(**values)
    from datetime import datetime
    epic.created_at = datetime.utcnow()
    epic.updated_at = datetime.utcnow()
    db.add(epic)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(epic)
    epic = _epic_query(db).filter(ManagedEpic.id == epic.id).first()
    return enrich_epic(epic)


@router.put("/{epic_id}", response_model=EpicResponse)
def update_epic(
    epic_id: str,
    payload: EpicUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("epic.edit"),
):
    epic = apply_project_setup_scope(_epic_query(db), Project, current_user).filter(ManagedEpic.id == epic_id).first()
    if epic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Epic not found")
    updates = payload.model_dump(exclude_unset=True)
    effective_project_id = updates.get("project_id", epic.project_id)
    if payload.project_id is not None:
        _get_manageable_project_or_403(db, payload.project_id, current_user)
        require_project_feature(db, payload.project_id, "epic", current_user)
    else:
        _get_manageable_project_or_403(db, epic.project_id, current_user)
        require_project_feature(db, epic.project_id, "epic", current_user)
    if payload.name is not None:
        _assert_name_unique(db, payload.name, effective_project_id, exclude_id=epic_id)
    if "end_date" in updates and "target_date" not in updates:
        updates["target_date"] = updates["end_date"]
    if "status" in updates:
        updates["status"] = _normalize_status(updates.get("status"))
    # Remove fields not in the DB table
    for field in ("end_date", "is_deleted", "deleted_at"):
        updates.pop(field, None)
    for key, val in updates.items():
        setattr(epic, key, val)
    from datetime import datetime
    epic.updated_at = datetime.utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    epic = _epic_query(db).filter(ManagedEpic.id == epic_id).first()
    return enrich_epic(epic)


@router.delete("/{epic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_epic(
    epic_id: str,
    db: Session = Depends(get_db),
    current_user: User = require_permission("epic.delete"),
):
    epic = apply_project_setup_scope(_epic_query(db), Project, current_user).filter(ManagedEpic.id == epic_id).first()
    if epic is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Epic not found")
    _get_manageable_project_or_403(db, epic.project_id, current_user)
    require_project_feature(db, epic.project_id, "epic", current_user)
    # Soft-delete: mark as deleted instead of removing the row (preserves task references)
    soft_delete(db, epic)
