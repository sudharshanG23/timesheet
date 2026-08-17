"""Milestone CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Milestone, Project, User
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_milestone,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import MilestoneCreate, MilestoneResponse, MilestoneUpdate, PaginatedResponse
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
from app.routers._common import log_activity

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "milestone"


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    return value[:_MAX_SLUG].strip("-")


def _generate_unique_slug(db: Session, name: str, project_id: int, exclude_id: int | None = None) -> str:
    base = _slugify(name) or _SLUG_FALLBACK
    candidate = base
    suffix = 1
    while True:
        q = _milestone_query(db).filter(Milestone.project_id == project_id, Milestone.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Milestone.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, project_id: int, exclude_id: int | None = None) -> None:
    """Milestone names must be unique within the same project."""
    slug = _make_slug(name)
    query = _milestone_query(db).filter(
        Milestone.project_id == project_id,
        func.lower(func.trim(Milestone.name)) == slug,
    )
    if exclude_id is not None:
        query = query.filter(Milestone.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A milestone named "{name.strip()}" already exists in this project.',
        )


def _get_project_or_404(db: Session, project_id: int) -> Project:
    project = active_query(db, Project).filter(Project.id == project_id).first()
    if project is None or project.organization_id != current_org_id():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_id")
    return project


def _get_manageable_project_or_403(db: Session, project_id: int, current_user: User) -> Project:
    project = _get_project_or_404(db, project_id)
    if not can_manage_project_setup(db, project, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project admin access required")
    return project


def _milestone_query(db: Session):
    return (
        active_query(db, Milestone)
        .join(Project, Milestone.project_id == Project.id)
        .filter(Project.organization_id == current_org_id())
        .options(joinedload(Milestone.project))
    )


def _get_milestone_or_404(db: Session, milestone_id: int) -> Milestone:
    milestone = _milestone_query(db).filter(Milestone.id == milestone_id).first()
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found")
    return milestone


_MS_SORT_FIELDS = {
    "name": Milestone.name,
    "start_date": Milestone.start_date,
    "due_date": Milestone.due_date,
    "budget_hours": Milestone.budget_hours,
    "status": Milestone.status,
    "created_at": Milestone.created_at,
    "id": Milestone.id,
}


@router.get("", response_model=PaginatedResponse[MilestoneResponse])
def list_milestones(
    project_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("milestone.view"),
):
    q = _milestone_query(db)
    q = apply_assigned_project_scope(q, Project, current_user)
    q = apply_project_feature_scope(q, Project, current_user, "milestone")
    if project_id is not None:
        require_project_feature(db, project_id, "milestone", current_user)
        q = q.filter(Milestone.project_id == project_id)
    if search:
        q = q.filter(Milestone.name.ilike(f"%{search}%"))
    q = apply_sort(q, sort_by, sort_order, _MS_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_milestone(m) for m in result["items"]]
    return result


@router.get("/{milestone_id}", response_model=MilestoneResponse)
def get_milestone(
    milestone_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("milestone.view"),
):
    milestone = apply_assigned_project_scope(_milestone_query(db), Project, current_user).filter(Milestone.id == milestone_id).first()
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found")
    require_project_feature(db, milestone.project_id, "milestone", current_user)
    return enrich_milestone(milestone)


@router.post("", response_model=MilestoneResponse, status_code=status.HTTP_201_CREATED)
def create_milestone(
    payload: MilestoneCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("milestone.create"),
):
    _get_manageable_project_or_403(db, payload.project_id, current_user)
    require_project_feature(db, payload.project_id, "milestone", current_user)
    _assert_name_unique(db, payload.name, payload.project_id)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name, payload.project_id)
    milestone = Milestone(**values)
    set_create_timestamps(milestone)
    db.add(milestone)
    db.commit()
    db.refresh(milestone)
    log_activity(db, "Milestone", "created", current_user, {"milestone_id": milestone.id, "name": milestone.name, "project_id": milestone.project_id})
    milestone = _milestone_query(db).filter(Milestone.id == milestone.id).first()
    return enrich_milestone(milestone)


@router.put("/{milestone_id}", response_model=MilestoneResponse)
def update_milestone(
    milestone_id: int,
    payload: MilestoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("milestone.edit"),
):
    milestone = apply_project_setup_scope(_milestone_query(db), Project, current_user).filter(Milestone.id == milestone_id).first()
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found")
    values = payload.model_dump(exclude_unset=True)
    new_project_id = values.get("project_id") or milestone.project_id
    if "project_id" in values and values["project_id"] is not None:
        _get_manageable_project_or_403(db, values["project_id"], current_user)
        require_project_feature(db, values["project_id"], "milestone", current_user)
    else:
        _get_manageable_project_or_403(db, milestone.project_id, current_user)
        require_project_feature(db, milestone.project_id, "milestone", current_user)
    if "name" in values and values["name"] is not None:
        _assert_name_unique(db, values["name"], new_project_id, exclude_id=milestone_id)
        values["slug"] = _generate_unique_slug(db, values["name"], new_project_id, exclude_id=milestone_id)
    apply_model_updates(milestone, values)
    db.commit()
    db.refresh(milestone)
    log_activity(db, "Milestone", "updated", current_user, {"milestone_id": milestone.id, "name": milestone.name, "project_id": milestone.project_id})
    milestone = _milestone_query(db).filter(Milestone.id == milestone.id).first()
    return enrich_milestone(milestone)


@router.delete("/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_milestone(
    milestone_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("milestone.delete"),
):
    milestone = apply_project_setup_scope(_milestone_query(db), Project, current_user).filter(Milestone.id == milestone_id).first()
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Milestone not found")
    _get_manageable_project_or_403(db, milestone.project_id, current_user)
    require_project_feature(db, milestone.project_id, "milestone", current_user)
    soft_delete(db, milestone)
    log_activity(db, "Milestone", "deleted", current_user, {"milestone_id": milestone_id})
