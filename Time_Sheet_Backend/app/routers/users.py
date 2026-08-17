"""User CRUD router."""
import csv
import io
import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.constants import DEFAULT_USER_PASSWORD
from app.database import get_db
from app.models import Department, Role, RolePermission, User, UserRoleAssignment
from app.routers._common import (
    apply_model_updates,
    apply_sort,
    current_org_id,
    enrich_user,
    get_record_or_404,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
)
from app.schemas import PaginatedResponse, UserCreate, UserResponse, UserUpdate
from app.utils import get_current_active_user, get_password_hash, is_admin
from app.utils.soft_delete import soft_delete
from app.services.email_service import send_welcome_email
from app.config import get_settings
from app.utils.current_org import set_current_organization_id, reset_current_organization_id

from sqlalchemy import func, or_, and_
from datetime import datetime, timedelta
from app.models import Task, TimeLog, Project, ProjectUser, Team, Organization
from app.models.team import TeamMember
from app.models import NotificationPreference
from app.utils.role_guards import get_assigned_project_ids, has_project_access, is_organization_admin
from app.services.permission_service import PermissionService, require_permission

router = APIRouter()
_MAX_SLUG = 150
_SLUG_FALLBACK = "user"


class PasswordResetRequest(BaseModel):
    new_password: str
    confirm_password: str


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
        q = org_scoped_query(db, User).filter(User.slug == candidate)
        if exclude_id is not None:
            q = q.filter(User.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _validate_role(db: Session, role_id: int | None) -> None:
    if role_id is None:
        return
    role = org_scoped_query(db, Role).filter(
        Role.id == role_id,
        Role.status == 1,
        Role.is_deleted == 0,
    ).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role_id")


def _validate_department(db: Session, department_id: int | None) -> None:
    if department_id is None:
        return
    department = org_scoped_query(db, Department).filter(Department.id == department_id).first()
    if department is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid department_id")


def _require_country_code(country_code: str | None) -> str:
    normalized = str(country_code or "").strip().upper()
    if not normalized:
        return "GLOBAL"
    return normalized


def _ensure_unique_email(db: Session, email: str, user_id: int | None = None) -> None:
    normalized = str(email).strip().lower()
    query = db.query(User).filter(
        User.email == normalized,
        User.is_deleted == 0,
        User.organization_id == current_org_id(),
    )
    if user_id is not None:
        query = query.filter(User.id != user_id)
    if query.first() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")


def _renumber_employee_ids(db: Session) -> None:
    active_users = (
        db.query(User)
        .filter(User.is_deleted == 0)
        .order_by(User.id.asc())
        .all()
    )
    counter = 1
    for user in active_users:
        cc = (user.country_code or "GLOBAL").upper()
        user.employee_id_display = f"EMP{cc}{counter:05d}"
        counter += 1

def _generate_employee_id(db: Session, country_code: str | None) -> str:
    # Not used for actual generation since we renumber
    return "PENDING"


def _get_soft_deleted_user_by_email(db: Session, email: str) -> User | None:
    return (
        db.query(User)
        .filter(
            User.organization_id == current_org_id(),
            User.email == email,
            User.is_deleted != 0,
        )
        .order_by(User.deleted_at.desc().nullslast(), User.id.desc())
        .first()
    )


async def _send_welcome_email(
    db: Session,
    *,
    user: User,
    created_by: User,
    initial_password: str,
    restored: bool = False,
    org_id: int | None = None,
) -> None:
    token = None
    if org_id is not None:
        token = set_current_organization_id(org_id)
    try:
        login_url = f"{get_settings().frontend_base_url}/login"
        await send_welcome_email(user.email, user.name, login_url, initial_password)
    finally:
        if token is not None:
            reset_current_organization_id(token)


def _user_query(db: Session):
    return org_scoped_query(db, User).options(
        joinedload(User.role),
        joinedload(User.role_assignments).joinedload(UserRoleAssignment.role),
        joinedload(User.role_assignments)
        .joinedload(UserRoleAssignment.role)
        .joinedload(Role.role_permissions)
        .joinedload(RolePermission.permission),
        joinedload(User.department),
        joinedload(User.organization),
        joinedload(User.creator),
        joinedload(User.updater),
    )


def _require_organization_admin(current_user: User) -> None:
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")


def _requested_role_ids(values: dict, fallback_role_id: int | None = None) -> tuple[list[int], int | None]:
    raw_role_ids = values.pop("role_ids", None)
    primary_role_id = values.pop("primary_role_id", None)
    if raw_role_ids is None:
        raw_role_ids = []
    role_ids: list[int] = []
    for role_id in raw_role_ids:
        try:
            value = int(role_id)
        except (TypeError, ValueError):
            continue
        if value not in role_ids:
            role_ids.append(value)
    explicit_role_id = values.get("role_id") or values.get("user_roles") or primary_role_id or fallback_role_id
    if explicit_role_id is not None:
        explicit_role_id = int(explicit_role_id)
        if explicit_role_id not in role_ids:
            role_ids.insert(0, explicit_role_id)
    if primary_role_id is None:
        primary_role_id = explicit_role_id
    return role_ids, int(primary_role_id) if primary_role_id is not None else None


def _scoped_visible_user_ids(db: Session, current_user: User) -> set[int]:
    if is_organization_admin(current_user):
        return set()
    visible_ids = {int(current_user.id)}
    project_ids = get_assigned_project_ids(db, current_user) or []
    if project_ids:
        rows = (
            db.query(ProjectUser.user_id)
            .filter(
                ProjectUser.project_id.in_(project_ids),
                ProjectUser.organization_id == current_user.organization_id,
                ProjectUser.is_deleted == 0,
                ProjectUser.status == 1,
            )
            .all()
        )
        visible_ids.update(int(user_id) for (user_id,) in rows if user_id is not None)

    return visible_ids


def _can_view_user(db: Session, target_user: User, current_user: User) -> bool:
    if target_user.id == current_user.id or is_organization_admin(current_user):
        return True
    return int(target_user.id) in _scoped_visible_user_ids(db, current_user)


def _validate_password_strength(password: str) -> None:
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long",
        )
    if not re.search(r"[A-Z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one uppercase letter",
        )
    if not re.search(r"[a-z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one lowercase letter",
        )
    if not re.search(r"[0-9]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least one number",
        )


_USER_SORT_FIELDS = {
    "name": User.name,
    "email": User.email,
    "status": User.status,
    "created_at": User.created_at,
    "id": User.id,
}


@router.get("/export")
def export_users(
    role_id: int | None = None,
    department_id: int | None = None,
    user_status: int | None = Query(None, alias="status"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.view"),
):
    """Export all matching users as a CSV file.  Requires org-admin privileges."""
    if not is_organization_admin(current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Organization admin access required")

    q = _user_query(db)
    if role_id is not None:
        q = q.filter(User.role_id == role_id)
    if department_id is not None:
        q = q.filter(User.department_id == department_id)
    if user_status is not None:
        q = q.filter(User.status == user_status)
    if search:
        like_term = f"%{search}%"
        q = q.filter((User.name.ilike(like_term)) | (User.email.ilike(like_term)))
    users = q.order_by(User.name).all()

    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Name", "Email", "Role", "Department", "Designation", "Employment Type", "Status", "Created At"])
        yield output.getvalue()
        for u in users:
            output = io.StringIO()
            enriched = enrich_user(u)
            writer = csv.writer(output)
            writer.writerow([
                enriched.get("id", ""),
                enriched.get("name", ""),
                enriched.get("email", ""),
                enriched.get("role_name", ""),
                enriched.get("department_name", ""),
                enriched.get("designation", ""),
                enriched.get("employment_type", ""),
                enriched.get("status", ""),
                enriched.get("created_at", ""),
            ])
            yield output.getvalue()

    return StreamingResponse(
        generate(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=users.csv"},
    )


@router.get("", response_model=PaginatedResponse[UserResponse])
def list_users(
    role_id: int | None = None,
    department_id: int | None = None,
    status: int | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=1000),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.view"),
):
    q = _user_query(db)
    if not is_organization_admin(current_user):
        visible_ids = _scoped_visible_user_ids(db, current_user)
        q = q.filter(User.id.in_(visible_ids))
    if role_id is not None:
        q = q.filter(User.role_id == role_id)
    if department_id is not None:
        q = q.filter(User.department_id == department_id)
    if status is not None:
        q = q.filter(User.status == status)
    if search:
        like_term = f"%{search}%"
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(User.department).outerjoin(User.role)
        q = q.outerjoin(CreatorAlias, CreatorAlias.id == User.created_by)
        q = q.filter(
            (User.name.ilike(like_term))
            | (User.email.ilike(like_term))
            | (User.employee_id_display.ilike(like_term))
            | (func.coalesce(Department.name, "").ilike(like_term))
            | (func.coalesce(Role.name, "").ilike(like_term))
            | (User.designation.ilike(like_term))
            | (CreatorAlias.name.ilike(like_term))
        )
    q = apply_sort(q, sort_by, sort_order, _USER_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    items = result["items"]
    user_ids = set()
    for u in items:
        try:
            if u.created_by is not None:
                user_ids.add(int(u.created_by))
        except (TypeError, ValueError):
            pass
        try:
            if u.updated_by is not None:
                user_ids.add(int(u.updated_by))
        except (TypeError, ValueError):
            pass
    name_lookup = {}
    if user_ids:
        rows = db.query(User.id, User.name).filter(User.id.in_(list(user_ids))).all()
        name_lookup = {row.id: row.name for row in rows}
    result["items"] = [enrich_user(u) for u in items]
    return result


@router.get("/me", response_model=UserResponse)
def get_current_user_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    user = _user_query(db).filter(User.id == current_user.id).first()
    if user is None:
        user = (
            db.query(User)
            .options(
                joinedload(User.role),
                joinedload(User.department),
                joinedload(User.organization),
            )
            .filter(User.id == current_user.id, User.is_deleted == 0)
            .first()
        )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return enrich_user(user)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.view"),
):
    user = _user_query(db).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not _can_view_user(db, user, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this user")
    return enrich_user(user)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.create"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    values = payload.model_dump()
    values["country_code"] = _require_country_code(values.get("country_code"))
    role_ids, primary_role_id = _requested_role_ids(values)
    normalized_email = str(payload.email).strip().lower()

    for role_id in role_ids:
        _validate_role(db, role_id)
    _validate_department(db, payload.department_id)
    _ensure_unique_email(db, normalized_email)

    # Validate password strength if explicitly provided
    if payload.password:
        _validate_password_strength(payload.password)

    initial_password = payload.password or DEFAULT_USER_PASSWORD
    requires_password_reset = 0 if payload.password else 1

    restored_user = _get_soft_deleted_user_by_email(db, normalized_email)
    if restored_user is not None:
        values["email"] = normalized_email
        values["password"] = get_password_hash(initial_password)
        values["slug"] = _generate_unique_slug(db, payload.name, exclude_id=restored_user.id)
        values["employee_id_display"] = _generate_employee_id(db, values["country_code"])
        values["is_deleted"] = 0
        values["deleted_at"] = None
        values["is_sso_user"] = 0
        values["token"] = None
        if primary_role_id is None:
            default_role = db.query(Role).filter(
                Role.organization_id == current_org_id(), Role.slug == "employee", Role.is_deleted == 0
            ).first()
            if default_role:
                primary_role_id = int(default_role.id)
        if primary_role_id is not None:
            values["role_id"] = primary_role_id
            values["user_roles"] = primary_role_id
    values["force_password_reset"] = requires_password_reset
    if restored_user is not None:
        apply_model_updates(restored_user, values, current_user)
        PermissionService(db).set_user_roles(
            restored_user,
            role_ids or ([primary_role_id] if primary_role_id is not None else []),
            primary_role_id=primary_role_id,
            actor_id=current_user.id,
        )
        try:
            db.commit()
        except IntegrityError as e:
            db.rollback()
            if "email" in str(e).lower() or "unique constraint" in str(e).lower():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from None
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e.orig)) from None
        db.refresh(restored_user)
        log_activity(db, "users", "create", current_user, {"user_id": restored_user.id})

        existing_prefs = (
            db.query(NotificationPreference)
            .filter(NotificationPreference.user_id == restored_user.id)
            .first()
        )
        if existing_prefs is None:
            db.add(NotificationPreference(user_id=restored_user.id))
            db.commit()

        user = _user_query(db).filter(User.id == restored_user.id).first()
        if user and user.email:
            background_tasks.add_task(
                _send_welcome_email,
                db,
                user=user,
                created_by=current_user,
                initial_password=initial_password,
                restored=True,
            )
        return enrich_user(user)

    values["email"] = normalized_email
    values["password"] = get_password_hash(initial_password)
    values["slug"] = _generate_unique_slug(db, payload.name)
    values["employee_id_display"] = _generate_employee_id(db, values["country_code"])
    values["force_password_reset"] = requires_password_reset
    values["created_by"] = current_user.id
    if primary_role_id is None:
        default_role = db.query(Role).filter(
            Role.organization_id == current_org_id(), Role.slug == "employee", Role.is_deleted == 0
        ).first()
        if default_role:
            primary_role_id = int(default_role.id)
    if primary_role_id is not None:
        values["role_id"] = primary_role_id
        values["user_roles"] = primary_role_id
    user = User(organization_id=current_org_id(), **values)
    set_create_timestamps(user, current_user)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "email" in str(e).lower() or "unique constraint" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from None
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e.orig)) from None
    db.refresh(user)
    PermissionService(db).set_user_roles(
        user,
        role_ids or ([primary_role_id] if primary_role_id is not None else []),
        primary_role_id=primary_role_id,
        actor_id=current_user.id,
    )
    db.commit()
    db.refresh(user)

    log_activity(db, "users", "create", current_user, {"user_id": user.id})

    # Create default notification preferences
    prefs = NotificationPreference(user_id=user.id)
    db.add(prefs)
    db.commit()

    _renumber_employee_ids(db)
    db.commit()

    user = _user_query(db).filter(User.id == user.id).first()

    # Send welcome email
    if user and user.email:
        background_tasks.add_task(
            _send_welcome_email,
            db,
            user=user,
            created_by=current_user,
            initial_password=initial_password,
            restored=False,
        )

    return enrich_user(user)


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.edit"),
):
    user = get_record_or_404(db, User, user_id)
    values = payload.model_dump(exclude_unset=True)
    values["country_code"] = _require_country_code(values.get("country_code", user.country_code))
    role_ids, primary_role_id = _requested_role_ids(values, fallback_role_id=user.role_id)
    if primary_role_id is not None:
        values["role_id"] = primary_role_id
        values["user_roles"] = primary_role_id
    for role_id in role_ids:
        _validate_role(db, role_id)
    _validate_department(db, values.get("department_id"))
    if "email" in values:
        values["email"] = str(values["email"]).strip().lower()
        _ensure_unique_email(db, values["email"], user_id=user_id)
    if "name" in values and values["name"] is not None:
        values["slug"] = _generate_unique_slug(db, values["name"], exclude_id=user_id)
    apply_model_updates(user, values, current_user)
    if role_ids:
        try:
            PermissionService(db).set_user_roles(
                user,
                role_ids,
                primary_role_id=primary_role_id,
                actor_id=current_user.id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "email" in str(e).lower() or "unique constraint" in str(e).lower():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from None
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e.orig)) from None
    _renumber_employee_ids(db)
    db.commit()
    db.refresh(user)
    user = _user_query(db).filter(User.id == user.id).first()
    log_activity(db, "users", "update", current_user, {"user_id": user.id})
    return enrich_user(user)


@router.put("/{user_id}/reset-password")
def reset_user_password(
    user_id: int,
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if not is_admin(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )

    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match",
        )

    _validate_password_strength(payload.new_password)

    user = get_record_or_404(db, User, user_id)
    user.password = get_password_hash(payload.new_password)
    user.updated_at = datetime.utcnow()
    db.commit()
    log_activity(db, "users", "reset_password", current_user, {"user_id": user.id})

    return {"message": "Password reset successfully"}


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.delete"),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )
    user = get_record_or_404(db, User, user_id)
    # Nullify task assignments so orphaned tasks remain in the project but unassigned
    db.query(Task).filter(
        Task.assigned_to == user_id,
        Task.is_deleted == 0,
    ).update({"assigned_to": None, "updated_at": datetime.utcnow()}, synchronize_session=False)
    soft_delete(db, user)
    log_activity(db, "users", "delete", current_user, {"user_id": user_id})
    db.commit()
    _renumber_employee_ids(db)
    db.commit()


@router.get("/{user_id}/profile-summary")
def get_user_profile_summary(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    user = _user_query(db).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not _can_view_user(db, user, current_user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this user")

    # Get active tasks
    # Join with TaskStatusBoard to identify completed tasks
    active_tasks_q = db.query(Task).filter(
        Task.assigned_to == user_id,
        Task.is_deleted == 0,
        Task.completed_at == None
    ).join(TaskStatusBoard, Task.status_id == TaskStatusBoard.id).filter(
        func.lower(TaskStatusBoard.name).notin_(["completed", "done", "cancelled"])
    ).order_by(Task.due_date.asc())
    
    active_tasks = active_tasks_q.all()

    # Get completed tasks (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    completed_tasks_q = db.query(Task).filter(
        Task.assigned_to == user_id,
        Task.is_deleted == 0,
        Task.completed_at >= thirty_days_ago
    ).order_by(Task.completed_at.desc())
    
    completed_tasks = completed_tasks_q.all()

    # Helper to format Task for frontend
    def fmt_task(t):
        return {
            "id": str(t.id),
            "name": t.name,
            "status": t.task_status_ref.name if t.task_status_ref else "todo",
            "priority": "high" if t.priority and t.priority >= 3 else "medium" if t.priority and t.priority == 2 else "low",
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
            "project_name": t.project.name if t.project else None,
            "project_id": str(t.project_id) if t.project_id else None,
            "estimated_hours": float(t.estimated_hours) if t.estimated_hours else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None
        }

    # Projects (active and past)
    # A project is active for a user if they have an active task in it
    active_project_ids = db.query(Task.project_id).filter(
        Task.assigned_to == user_id,
        Task.is_deleted == 0,
        Task.completed_at == None
    ).distinct().all()
    active_project_ids = [p[0] for p in active_project_ids]
    
    active_projects = db.query(Project).filter(Project.id.in_(active_project_ids)).all() if active_project_ids else []
    
    # Teams
    teams = db.query(Team).join(TeamMember, Team.id == TeamMember.team_id).filter(
        TeamMember.user_id == user_id,
        TeamMember.is_active == True
    ).all()

    # Hours
    now = datetime.utcnow()
    week_start = now - timedelta(days=now.weekday())
    month_start = now - timedelta(days=30)
    
    hours_this_week = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == user_id,
        TimeLog.date >= week_start.date()
    ).scalar() or 0.0
    
    hours_this_month = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == user_id,
        TimeLog.date >= month_start.date()
    ).scalar() or 0.0
    
    total_hours = db.query(func.sum(TimeLog.hours)).filter(
        TimeLog.user_id == user_id
    ).scalar() or 0.0

    # Task Stats
    total_count = db.query(Task).filter(Task.assigned_to == user_id, Task.is_deleted == 0).count()
    completed_total = db.query(Task).filter(Task.assigned_to == user_id, Task.is_deleted == 0, Task.completed_at != None).count()
    overdue_count = db.query(Task).filter(
        Task.assigned_to == user_id,
        Task.is_deleted == 0,
        Task.due_date < now.date(),
        Task.completed_at == None
    ).count()

    return {
        "user": {
            "id": str(user.id),
            "full_name": user.name,
            "email": user.email,
            "role": user.role.name if user.role else "employee",
            "position": user.designation,
            "avatar_url": None,
            "is_active": True,
            "department": {"id": str(user.department_id), "name": user.department.name} if user.department else None
        },
        "active_tasks": [fmt_task(t) for t in active_tasks],
        "completed_tasks_last_30d": [fmt_task(t) for t in completed_tasks],
        "projects": {
            "active": [{
                "id": str(p.id),
                "name": p.name,
                "status": "active",
                "progress": 50, # Placeholder
                "total_tasks": 10,
                "completed_tasks": 5,
                "role": "Member"
            } for p in active_projects],
            "past": []
        },
        "teams": [{
            "id": str(t.id),
            "name": t.name,
            "role": "Member",
            "member_count": len(t.members)
        } for t in teams],
        "hours": {
            "this_week": float(hours_this_week),
            "this_month": float(hours_this_month),
            "total": float(total_hours),
            "by_week": []
        },
        "task_stats": {
            "total": total_count,
            "active": len(active_tasks),
            "completed_total": completed_total,
            "overdue": overdue_count,
            "in_progress": 0,
            "by_status": {},
            "by_priority": {}
        },
        "recent_activity": []
    }
