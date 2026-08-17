"""Sprint CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Sprint, Project, User, Milestone
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_sprint,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import SprintCreate, SprintResponse, SprintUpdate, PaginatedResponse
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.role_guards import (
    apply_assigned_project_scope,
    apply_project_feature_scope,
    apply_project_setup_scope,
    can_manage_project_setup,
    require_project_feature,
)
from app.utils.soft_delete import active_query, soft_delete

router = APIRouter()
MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "sprint"
DUPLICATE_MESSAGE = "sprint with this name already exists in this project"


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _assert_name_unique(db: Session, name: str, project_id: int, exclude_id: int | None = None) -> None:
    """Check sprint name uniqueness within the same project (not org-wide)."""
    normalized = _make_slug(name)
    q = org_scoped_query(db, Sprint).filter(
        Sprint.project_id == project_id,
        func.lower(func.trim(Sprint.name)) == normalized,
    )
    if exclude_id is not None:
        q = q.filter(Sprint.id != exclude_id)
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


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base_slug = _slugify(name) or SLUG_FALLBACK
    candidate = base_slug
    suffix = 1
    while True:
        q = org_scoped_query(db, Sprint).filter(Sprint.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Sprint.id != exclude_id)
        if not q.first():
            return candidate
        suffix_text = f"-{suffix}"
        candidate = f"{base_slug[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
        suffix += 1


def _get_project_or_400(db: Session, project_id: int) -> Project:
    project = active_query(db, Project).filter(
        Project.id == project_id,
        Project.organization_id == current_org_id(),
    ).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")
    return project

def _validate_milestone_for_project(db: Session, milestone_id: int | None, project_id: int) -> None:
    if milestone_id is None:
        return
    milestone = active_query(db, Milestone).join(Project, Milestone.project_id == Project.id).filter(
        Milestone.id == milestone_id,
        Milestone.project_id == project_id,
        Project.organization_id == current_org_id(),
        Project.is_deleted == 0,
    ).first()
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid milestone_id for this project")


def _get_manageable_project_or_403(db: Session, project_id: int, current_user: User) -> Project:
    project = _get_project_or_400(db, project_id)
    if not can_manage_project_setup(db, project, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project admin access required")
    return project


def _require_sprint_feature(db: Session, project_id: int) -> None:
    require_project_feature(db, project_id, "sprint")


def _sprint_query(db: Session):
    return (
        org_scoped_query(db, Sprint)
        .join(Project, Sprint.project_id == Project.id)
        .filter(Project.organization_id == current_org_id(), Project.is_deleted == 0)
        .options(joinedload(Sprint.project), joinedload(Sprint.milestone))
    )


_SORT_FIELDS = {
    "name": Sprint.name,
    "status": Sprint.status,
    "start_date": Sprint.start_date,
    "end_date": Sprint.end_date,
    "created_at": Sprint.created_at,
    "id": Sprint.id,
}


@router.get("", response_model=PaginatedResponse[SprintResponse])
def list_sprints(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    project_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("sprint.view"),
):
    q = _sprint_query(db)
    q = apply_assigned_project_scope(q, Project, current_user)
    q = apply_project_feature_scope(q, Project, current_user, "sprint")
    if search:
        q = q.filter(Sprint.name.ilike(f"%{search}%"))
    if project_id is not None:
        _require_sprint_feature(db, project_id)
        q = q.filter(Sprint.project_id == project_id)
    q = apply_sort(q, sort_by, sort_order, _SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_sprint(s) for s in result["items"]]
    return result


@router.get("/{sprint_id}", response_model=SprintResponse)
def get_sprint(
    sprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("sprint.view"),
):
    sprint = apply_assigned_project_scope(_sprint_query(db), Project, current_user).filter(Sprint.id == sprint_id).first()
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    _require_sprint_feature(db, sprint.project_id)
    return enrich_sprint(sprint)


@router.post("", response_model=SprintResponse, status_code=status.HTTP_201_CREATED)
def create_sprint(
    payload: SprintCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("sprint.create"),
):
    _get_manageable_project_or_403(db, payload.project_id, current_user)
    _require_sprint_feature(db, payload.project_id)
    _assert_name_unique(db, payload.name, payload.project_id)
    _validate_milestone_for_project(db, payload.milestone_id, payload.project_id)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)
    sprint = Sprint(organization_id=current_org_id(), **values)
    set_create_timestamps(sprint)
    db.add(sprint)
    log_activity(db, "Sprint", "created", current_user, {"sprint_name": sprint.name, "project_id": sprint.project_id})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    db.refresh(sprint)
    sprint = _sprint_query(db).filter(Sprint.id == sprint.id).first()
    return enrich_sprint(sprint)


@router.put("/{sprint_id}", response_model=SprintResponse)
def update_sprint(
    sprint_id: int,
    payload: SprintUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("sprint.edit"),
):
    sprint = apply_project_setup_scope(_sprint_query(db), Project, current_user).filter(Sprint.id == sprint_id).first()
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    updates = payload.model_dump(exclude_unset=True)
    # Determine target project ID
    target_project_id = payload.project_id if payload.project_id is not None else sprint.project_id
    if payload.project_id is not None:
        _get_manageable_project_or_403(db, payload.project_id, current_user)
        _require_sprint_feature(db, payload.project_id)
    else:
        _get_manageable_project_or_403(db, sprint.project_id, current_user)
        _require_sprint_feature(db, sprint.project_id)
    if payload.name is not None:
        _assert_name_unique(db, payload.name, target_project_id, exclude_id=sprint_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=sprint_id)
    # Validate milestone if provided in the update
    if "milestone_id" in payload.model_fields_set:
        _validate_milestone_for_project(db, payload.milestone_id, target_project_id)
    apply_model_updates(sprint, updates)
    log_activity(db, "Sprint", "updated", current_user, {"sprint_id": sprint.id, "sprint_name": sprint.name})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_MESSAGE) from None
    sprint = _sprint_query(db).filter(Sprint.id == sprint_id).first()
    return enrich_sprint(sprint)


@router.delete("/{sprint_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sprint(
    sprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("sprint.delete"),
):
    sprint = apply_project_setup_scope(_sprint_query(db), Project, current_user).filter(Sprint.id == sprint_id).first()
    if sprint is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sprint not found")
    _get_manageable_project_or_403(db, sprint.project_id, current_user)
    _require_sprint_feature(db, sprint.project_id)
    log_activity(db, "Sprint", "deleted", current_user, {"sprint_id": sprint.id, "sprint_name": sprint.name})
    soft_delete(db, sprint)
