"""Project type CRUD router."""
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ProjectType, User
from app.models.project import Project
from app.routers._common import apply_model_updates, apply_sort, current_org_id, enrich_project_type, get_record_or_404, log_activity, org_scoped_query, paginate_query, set_create_timestamps
from app.schemas import PaginatedResponse, ProjectTypeCreate, ProjectTypeResponse, ProjectTypeUpdate
from app.services.permission_service import require_permission
from app.utils import get_current_active_user
from app.utils.soft_delete import soft_delete

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "project-type"


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    return value[:_MAX_SLUG].strip("-")


def _generate_unique_slug(db: Session, name: str, exclude_id: int | None = None) -> str:
    base = _slugify(name) or _SLUG_FALLBACK
    candidate = base
    suffix = 1
    while True:
        q = org_scoped_query(db, ProjectType).filter(ProjectType.slug == candidate)
        if exclude_id is not None:
            q = q.filter(ProjectType.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    slug = _make_slug(name)
    query = org_scoped_query(db, ProjectType).filter(
        func.lower(func.trim(ProjectType.name)) == slug
    )
    if exclude_id is not None:
        query = query.filter(ProjectType.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A project type named "{name.strip()}" already exists.',
        )


_PT_SORT_FIELDS = {"name": ProjectType.name, "status": ProjectType.status, "created_at": ProjectType.created_at, "id": ProjectType.id}


def _project_type_query(db: Session):
    return org_scoped_query(db, ProjectType).options(
        joinedload(ProjectType.creator),
        joinedload(ProjectType.updater),
    )


@router.get("", response_model=PaginatedResponse[ProjectTypeResponse])
def list_project_types(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_type.view"),
):
    q = _project_type_query(db)
    if search:
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(CreatorAlias, ProjectType.created_by == CreatorAlias.id)
        q = q.filter(
            (ProjectType.name.ilike(f"%{search}%")) |
            (CreatorAlias.name.ilike(f"%{search}%"))
        )
    q = apply_sort(q, sort_by, sort_order, _PT_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_project_type(pt) for pt in result["items"]]
    return result


@router.get("/{project_type_id}", response_model=ProjectTypeResponse)
def get_project_type(
    project_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_type.view"),
):
    project_type = _project_type_query(db).filter(ProjectType.id == project_type_id).first()
    if project_type is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project type not found")
    return enrich_project_type(project_type)


@router.post("", response_model=ProjectTypeResponse, status_code=status.HTTP_201_CREATED)
def create_project_type(
    payload: ProjectTypeCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_type.create"),
):
    _assert_name_unique(db, payload.name)
    values = payload.model_dump()
    values["slug"] = _generate_unique_slug(db, payload.name)
    project_type = ProjectType(organization_id=current_org_id(), **values)
    set_create_timestamps(project_type, current_user)
    db.add(project_type)
    db.commit()
    db.refresh(project_type)
    return enrich_project_type(project_type)


@router.put("/{project_type_id}", response_model=ProjectTypeResponse)
def update_project_type(
    project_type_id: int,
    payload: ProjectTypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_type.edit"),
):
    project_type = get_record_or_404(db, ProjectType, project_type_id)
    updates = payload.model_dump(exclude_unset=True)
    if payload.name is not None:
        _assert_name_unique(db, payload.name, exclude_id=project_type_id)
        updates["slug"] = _generate_unique_slug(db, payload.name, exclude_id=project_type_id)
    apply_model_updates(project_type, updates, current_user)
    db.commit()
    db.refresh(project_type)
    return enrich_project_type(project_type)


@router.delete("/{project_type_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project_type(
    project_type_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("project_type.delete"),
):
    project_type = get_record_or_404(db, ProjectType, project_type_id)
    active_projects = (
        db.query(Project)
        .filter(Project.project_type_id == project_type_id, Project.is_deleted == 0)
        .count()
    )
    if active_projects:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete project type: {active_projects} active project(s) reference it.",
        )
    soft_delete(db, project_type)
    log_activity(db, "ProjectType", "deleted", current_user, {
        "project_type_id": project_type.id,
        "project_type_name": project_type.name,
        "slug": project_type.slug,
    })
    db.commit()
