"""Project CRUD router."""
import re
import unicodedata
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ProjectClient, Project, ProjectType, ProjectUser, Role, Task, User, ProjectSetting
from app.models.milestone import Milestone
from app.models.sprint import Sprint
from app.models.epic import ManagedEpic
from app.models.task_assignment_log import TaskAssignmentLog
from app.models.task_status_log import TaskStatusLog
from app.models.timesheet_entry import TimesheetEntry
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_project,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import PaginatedResponse, ProjectCreate, ProjectResponse, ProjectUpdate
from app.utils import get_current_active_user
from app.utils.role_guards import apply_assigned_project_scope, has_project_access, is_organization_admin
from app.utils.soft_delete import soft_delete

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "project"


class ProjectMemberResponse(BaseModel):
    id: int
    full_name: str
    email: str
    position: str | None = None
    role: str
    avatar_url: str | None = None
    employee_code: str | None = None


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
        q = org_scoped_query(db, Project).filter(Project.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Project.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    slug = _make_slug(name)
    query = org_scoped_query(db, Project).filter(
        func.lower(func.trim(Project.name)) == slug
    )
    if exclude_id is not None:
        query = query.filter(Project.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A project named "{name.strip()}" already exists.',
        )


def _assert_code_unique(db: Session, code: str | None, exclude_id: int | None = None) -> None:
    if not code or not code.strip():
        return
    query = org_scoped_query(db, Project).filter(
        func.lower(func.trim(Project.code)) == func.lower(func.trim(code))
    )
    if exclude_id is not None:
        query = query.filter(Project.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A project with code "{code.strip()}" already exists.',
        )


def _validate_client(db: Session, client_id: int | None) -> None:
    if client_id is None:
        return
    client_record = org_scoped_query(db, ProjectClient).filter(ProjectClient.id == client_id).first()
    if client_record is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid client_id")


def _validate_project_type(db: Session, project_type_id: int | None) -> None:
    if project_type_id is None:
        return
    project_type = org_scoped_query(db, ProjectType).filter(ProjectType.id == project_type_id).first()
    if project_type is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid project_type_id")


def _require_country_code(country_code: str | None) -> str:
    normalized = str(country_code or "").strip().upper()
    if not normalized:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="country_code is required")
    return normalized



def _renumber_project_codes(db: Session) -> None:
    active_projects = (
        db.query(Project)
        .order_by(Project.id.asc())
        .all()
    )
    counters = {}
    for project in active_projects:
        cc = (project.country_code or "GLOBAL").upper()
        if cc not in counters:
            counters[cc] = 1
        else:
            counters[cc] += 1
        project.code = f"PRO{cc}{counters[cc]:05d}"

def _generate_project_code(db: Session, country_code: str | None) -> str:
    # Not used, renumber handles it
    return "PENDING"


def _project_query(db: Session):
    return org_scoped_query(db, Project).options(
        joinedload(Project.client),
        joinedload(Project.project_type),
        joinedload(Project.project_manager),
        joinedload(Project.creator),
        joinedload(Project.updater),
        joinedload(Project.settings),
    )


_PROJ_SORT_FIELDS = {
    "name": Project.name,
    "start_date": Project.start_date,
    "end_date": Project.end_date,
    "status": Project.status,
    "created_at": Project.created_at,
    "id": Project.id,
    "country_code": Project.country_code,
}

@router.get("", response_model=PaginatedResponse[ProjectResponse])
def list_projects(
    client_id: int | None = None,
    project_type_id: int | None = None,
    department_id: int | None = Query(None, description="Filter to projects with at least one assigned member in this department."),
    status: int | None = None,
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    q = _project_query(db)
    q = apply_assigned_project_scope(q, Project, current_user)

    if client_id is not None:
        q = q.filter(Project.client_id == client_id)
    if project_type_id is not None:
        q = q.filter(Project.project_type_id == project_type_id)
    if department_id is not None:
        # A project "belongs to" a department transitively: any of its assigned
        # users (ProjectUser link or the Project's own manager) sits in that
        # department. Use EXISTS on ProjectUser join to keep the query a
        # single-row-per-project list.
        dept_subq = (
            db.query(ProjectUser.project_id)
            .join(User, User.id == ProjectUser.user_id)
            .filter(
                ProjectUser.project_id == Project.id,
                ProjectUser.is_deleted == 0,
                User.is_deleted == 0,
                User.department_id == department_id,
            )
        )
        q = q.filter(dept_subq.exists())
    if status is not None:
        q = q.filter(Project.status == status)
    if search:
        like_term = f"%{search}%"
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(ProjectClient, ProjectClient.id == Project.client_id)
        q = q.outerjoin(User, User.id == Project.project_manager_id)
        q = q.outerjoin(CreatorAlias, CreatorAlias.id == Project.created_by)
        q = q.filter(
            (Project.name.ilike(like_term))
            | (Project.code.ilike(like_term))
            | (ProjectClient.name.ilike(like_term))
            | (func.coalesce(User.name, "").ilike(like_term))
            | (CreatorAlias.name.ilike(like_term))
        )
    q = apply_sort(q, sort_by, sort_order, _PROJ_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [enrich_project(p) for p in result["items"]]
    return result


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project = _project_query(db).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if not has_project_access(db, project, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this project")
    return enrich_project(project)


@router.get("/{project_id}/members", response_model=list[ProjectMemberResponse])
def list_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    project = _project_query(db).filter(Project.id == project_id).first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if not has_project_access(db, project, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this project's team members",
        )

    members_by_id: dict[int, ProjectMemberResponse] = {}

    def add_member(user: User | None, role_name: str) -> None:
        if user is None or getattr(user, "is_deleted", 0) != 0:
            return
        existing = members_by_id.get(int(user.id))
        if existing is not None and existing.role == "Project Manager":
            return
        members_by_id[int(user.id)] = ProjectMemberResponse(
            id=int(user.id),
            full_name=(user.full_name or user.name or user.email or "Unknown Member").strip(),
            email=user.email,
            position=(user.designation or None),
            role=role_name,
            avatar_url=user.avatar_url,
            employee_code=(user.employee_id_display or None),
        )

    memberships = (
        db.query(ProjectUser, User, Role)
        .join(User, User.id == ProjectUser.user_id)
        .outerjoin(Role, Role.id == ProjectUser.role_id)
        .filter(
            ProjectUser.project_id == project_id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
            User.is_deleted == 0,
        )
        .all()
    )
    for membership, user, role in memberships:
        role_name = "Employee"
        if role is not None and role.name:
            role_name = role.name
        add_member(user, role_name)



    task_assignees = (
        db.query(User)
        .join(Task, Task.assigned_to == User.id)
        .filter(
            Task.project_id == project_id,
            Task.is_deleted == 0,
            User.is_deleted == 0,
        )
        .distinct()
        .all()
    )
    for assignee in task_assignees:
        add_member(assignee, "Task Assignee")

    return sorted(members_by_id.values(), key=lambda member: member.full_name.lower())


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")
    _assert_name_unique(db, payload.name)
    _validate_client(db, payload.client_id)
    _validate_project_type(db, payload.project_type_id)
    values = payload.model_dump()
    values["country_code"] = _require_country_code(values.get("country_code"))
    settings_data = values.pop("settings", None)
    values["slug"] = _generate_unique_slug(db, payload.name)
    values["code"] = _generate_project_code(db, values.get("country_code"))
    org_id = current_org_id()
    project = Project(organization_id=org_id, **values)
    set_create_timestamps(project, current_user)
    db.add(project)
    db.commit()
    db.refresh(project)

    if settings_data:
        settings_data["timesheet"] = 1  # Timesheet is always mandatory
        project_setting = ProjectSetting(organization_id=org_id, project_id=project.id, **settings_data)
        set_create_timestamps(project_setting, current_user)
        db.add(project_setting)
    else:
        project_setting = ProjectSetting(organization_id=org_id, project_id=project.id, milestone=0, epic=0, sprint=0, timesheet=1, task=0)
        set_create_timestamps(project_setting, current_user)
        db.add(project_setting)
    
    from app.models.project_user import ProjectUser
    pu_creator = ProjectUser(
        organization_id=org_id,
        project_id=project.id,
        user_id=current_user.id,
        status=1
    )
    set_create_timestamps(pu_creator)
    db.add(pu_creator)
        
    db.commit()

    log_activity(db, "Project", "created", current_user, {
        "project_id": project.id,
        "project_name": project.name,
    })
    db.commit()
    _renumber_project_codes(db)
    db.commit()

    project = _project_query(db).filter(Project.id == project.id).first()
    return enrich_project(project)


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")
    project = get_record_or_404(db, Project, project_id)
    values = payload.model_dump(exclude_unset=True)
    settings_data = values.pop("settings", None)
    if "name" in values and values["name"] is not None:
        _assert_name_unique(db, values["name"], exclude_id=project_id)
        values["slug"] = _generate_unique_slug(db, values["name"], exclude_id=project_id)
    values["country_code"] = _require_country_code(values.get("country_code", project.country_code))
    if "code" in values:
        _assert_code_unique(db, values["code"], exclude_id=project_id)
    _validate_client(db, values.get("client_id"))
    _validate_project_type(db, values.get("project_type_id"))
    apply_model_updates(project, values, current_user)
    
    if settings_data:
        settings_data["timesheet"] = 1  # Timesheet is always mandatory
        if project.settings:
            apply_model_updates(project.settings, settings_data, current_user)
        else:
            project_setting = ProjectSetting(organization_id=current_org_id(), project_id=project.id, **settings_data)
            set_create_timestamps(project_setting, current_user)
            db.add(project_setting)

    db.commit()
    db.refresh(project)
    log_activity(db, "Project", "updated", current_user, {
        "project_id": project.id,
        "project_name": project.name,
    })
    db.commit()
    _renumber_project_codes(db)
    db.commit()
    project = _project_query(db).filter(Project.id == project.id).first()
    return enrich_project(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")
    project = get_record_or_404(db, Project, project_id)
    soft_delete(db, project)
    log_activity(db, "Project", "deleted", current_user, {
        "project_id": project_id,
        "project_name": project.name,
    })
    db.commit()
    _renumber_project_codes(db)
    db.commit()

    # ── Cascade soft-delete dependents ────────────────────────────────────────
    # Soft-deleting a project must also soft-delete every active dependent row
    # that references it; otherwise dangling milestones/sprints/etc remain
    # visible in lists and break uniqueness when the project is re-created.
    now = datetime.utcnow()
    cascade_models: list[tuple[type, str]] = [
        (Task,             "task"),
        (Milestone,        "milestone"),
        (Sprint,           "sprint"),
        (ManagedEpic,      "epic"),
        (ProjectUser,      "project_user"),
        (TimesheetEntry,   "timesheet_entry"),
    ]
    for model, _label in cascade_models:
        # Some cascade models (e.g. ManagedEpic UUID PK) keep ``is_deleted`` as
        # the canonical active flag; updated_at is only updated when the column
        # exists on the model.
        update_values: dict = {"is_deleted": 1}
        if hasattr(model, "deleted_at"):
            update_values["deleted_at"] = now
        if hasattr(model, "updated_at"):
            update_values["updated_at"] = now
        db.query(model).filter(
            model.project_id == project_id,
            model.is_deleted == 0,
        ).update(update_values, synchronize_session=False)

    # Log tables (TaskAssignmentLog, TaskStatusLog) link through Task, so they
    # become invisible once their parent task is soft-deleted; we only need to
    # purge them when the project itself is later restored / hard-deleted.

    db.commit()
