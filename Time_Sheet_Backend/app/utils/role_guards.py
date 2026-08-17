"""Role-based access helpers for the Excel-spec schema."""
from __future__ import annotations

from typing import Iterable

from fastapi import Depends, HTTPException, status
from sqlalchemy import and_, exists, or_
from sqlalchemy.sql import func
from sqlalchemy.orm import Session

from app.models import Project, ProjectUser, Role, User
from app.services.permission_catalog import resolve_canonical_role_key
from app.utils.security import get_current_active_user

ADMIN_ROLES = {"system-admin"}
MANAGER_ROLES = ADMIN_ROLES | {"project-manager"}
LEAD_ROLES = MANAGER_ROLES
ORGANIZATION_ADMIN_ROLES = ADMIN_ROLES
PROJECT_ADMIN_ROLES = {"project-manager"}
PROJECT_USER_ROLES = {"employee"}
_PROJECT_MANAGER_IDENTIFIERS = ("project-manager", "project-admin", "manager", "team-lead", "lead")
_SYSTEM_ADMIN_IDENTIFIERS = ("system-admin", "admin", "org-admin", "organization-admin", "super-admin")
_ORGANIZATION_ADMIN_IDENTIFIERS = {"system-admin", "org-admin", "organization-admin", "super-admin"}


def _binary_flag(value, default: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return default
    return default


def _text_attr(obj, attr: str) -> str | None:
    value = getattr(obj, attr, None)
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return None


def _normalized_identifier(value: str | None) -> str:
    return (value or "").strip().lower().replace("_", "-").replace(" ", "-")


def _role_name(user: User) -> str:
    if user.role is None or user.role.name is None:
        return ""
    return user.role.name.strip().lower()


def _role_slug(user: User) -> str:
    role = getattr(user, "role", None)
    value = _text_attr(role, "slug") if role is not None else None
    return str(value or "").strip().lower()


def _role_is_active(user: User) -> bool:
    role = getattr(user, "role", None)
    if role is None:
        return True
    return _binary_flag(getattr(role, "is_deleted", 0), 0) == 0 and _binary_flag(getattr(role, "status", 1), 1) == 1


def _canonical_role(user: User) -> str | None:
    if not _role_is_active(user):
        return None
    role = getattr(user, "role", None)
    return resolve_canonical_role_key(
        role_name=_text_attr(role, "name") or _text_attr(user, "role_name"),
        role_slug=_text_attr(role, "slug") or _text_attr(user, "role_slug"),
        is_admin_role=_binary_flag(getattr(role, "is_admin_role", 0), 0) or _binary_flag(getattr(user, "is_admin", 0), 0),
    )


def require_roles(allowed_roles: Iterable[str]):
    """FastAPI dependency that requires one of the given role names."""

    normalized = {role.strip().lower() for role in allowed_roles}
    canonical_allowed = {
        canonical
        for role in normalized
        if (canonical := resolve_canonical_role_key(role_name=role, role_slug=role)) is not None
    }

    async def checker(current_user: User = Depends(get_current_active_user)) -> User:
        role_key = _canonical_role(current_user)
        if role_key not in canonical_allowed and _role_name(current_user) not in normalized and _role_slug(current_user) not in normalized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(sorted(normalized))}",
            )
        return current_user

    return checker


def require_admin():
    """FastAPI dependency that requires organization admin access (checks is_admin flag or admin role)."""
    async def checker(current_user: User = Depends(get_current_active_user)) -> User:
        if not is_organization_admin(current_user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Organization admin access required.",
            )
        return current_user

    return checker


def require_manager():
    return require_roles(MANAGER_ROLES)


def require_lead():
    return require_roles(LEAD_ROLES)


def is_admin(user: User) -> bool:
    return is_organization_admin(user)


def is_organization_admin(user: User) -> bool:
    if not _role_is_active(user):
        return False
    role = getattr(user, "role", None)
    role_name = _normalized_identifier(_text_attr(role, "name"))
    return (
        _binary_flag(getattr(user, "is_admin", 0), 0) == 1
        or _binary_flag(getattr(role, "is_admin_role", 0), 0) == 1
        or _role_slug(user) in _ORGANIZATION_ADMIN_IDENTIFIERS
        or role_name in _ORGANIZATION_ADMIN_IDENTIFIERS
    )


def is_project_admin_role(user: User) -> bool:
    if is_organization_admin(user):
        return True
    return _canonical_role(user) == "project-manager"


def is_project_user_role(user: User) -> bool:
    return not is_project_admin_role(user)


def is_manager(user: User) -> bool:
    return is_organization_admin(user) or is_project_admin_role(user)

def is_lead_or_above(user: User) -> bool:
    return is_project_admin_role(user)


def is_super_admin(user: User) -> bool:
    return _role_slug(user) == "system-admin" or is_organization_admin(user)


def is_system_admin(user: User) -> bool:
    return is_organization_admin(user)


def is_project_manager(user: User) -> bool:
    return is_project_admin_role(user)


def is_employee(user: User) -> bool:
    return is_project_user_role(user)


def assigned_project_condition(project_model, current_user: User):
    membership = exists().where(
        and_(
            ProjectUser.project_id == project_model.id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        )
    )
    return membership


def apply_assigned_project_scope(query, project_model, current_user: User):
    if is_organization_admin(current_user):
        return query
    return query.filter(assigned_project_condition(project_model, current_user))


def project_setup_access_condition(project_model, current_user: User):
    normalized_slug = func.replace(func.replace(func.lower(func.trim(Role.slug)), "_", "-"), " ", "-")
    normalized_name = func.replace(func.replace(func.lower(func.trim(Role.name)), "_", "-"), " ", "-")
    membership_project_admin = exists().where(
        and_(
            ProjectUser.project_id == project_model.id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
            ProjectUser.role_id == Role.id,
            Role.is_deleted == 0,
            or_(
                Role.is_admin_role == 1,
                normalized_slug.in_(_PROJECT_MANAGER_IDENTIFIERS),
                normalized_name.in_(_PROJECT_MANAGER_IDENTIFIERS),
                normalized_slug.in_(_SYSTEM_ADMIN_IDENTIFIERS),
                normalized_name.in_(_SYSTEM_ADMIN_IDENTIFIERS),
            ),
        )
    )

    return membership_project_admin


def func_lower_role_name(role_name_column):
    return func.lower(func.trim(role_name_column))


def apply_project_setup_scope(query, project_model, current_user: User):
    if is_organization_admin(current_user):
        return query
    return query.filter(project_setup_access_condition(project_model, current_user))


def project_feature_enabled_condition(project_model, feature: str):
    from app.models.project_setting import ProjectSetting

    if feature not in {"milestone", "epic", "sprint", "task", "timesheet"}:
        raise ValueError(f"Unsupported project feature: {feature}")
    return exists().where(
        and_(
            ProjectSetting.project_id == project_model.id,
            getattr(ProjectSetting, feature) == 1,
            ProjectSetting.is_deleted == 0,
        )
    )
    if is_project_admin_role(current_user):
        return or_(membership, project_model.project_manager_id == current_user.id)
    return membership


def apply_project_feature_scope(query, project_model, current_user: User, feature: str):
    """Hide disabled project features from all non-system-admin users."""
    if is_organization_admin(current_user):
        return query
    return query.filter(project_feature_enabled_condition(project_model, feature))


def get_assigned_project_ids(db: Session, current_user: User) -> list[int] | None:
    if is_organization_admin(current_user):
        return None

    project_ids = {
        int(project_id)
        for (project_id,) in db.query(Project.id)
        .filter(
            Project.organization_id == current_user.organization_id,
            Project.is_deleted == 0,
            assigned_project_condition(Project, current_user),
        )
        .all()
    }
    return sorted(project_ids)


def has_project_access(db: Session, project: Project, current_user: User) -> bool:
    if is_organization_admin(current_user):
        return True
    return (
        db.query(ProjectUser.id)
        .filter(
            ProjectUser.project_id == project.id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
        )
        .first()
        is not None
    )


def _project_membership_role_name(db: Session, project_id: int, current_user: User) -> str:
    role = (
        db.query(Role.name, Role.slug, Role.is_admin_role)
        .join(ProjectUser, ProjectUser.role_id == Role.id)
        .filter(
            ProjectUser.project_id == project_id,
            ProjectUser.user_id == current_user.id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
            Role.is_deleted == 0,
        )
        .first()
    )
    if not role:
        return ""
    return resolve_canonical_role_key(
        role_name=role[0],
        role_slug=role[1],
        is_admin_role=role[2],
    ) or ""


def can_manage_project_setup(db: Session, project: Project, current_user: User) -> bool:
    if is_organization_admin(current_user):
        return True
    if not has_project_access(db, project, current_user):
        return False
    if is_project_admin_role(current_user):
        return True
    return _project_membership_role_name(db, int(project.id), current_user) in PROJECT_ADMIN_ROLES


def can_modify_task(task, current_user: User) -> bool:
    return is_manager(current_user) or getattr(task, "assigned_to", None) == current_user.id


def can_delete_task(task, current_user: User) -> bool:
    return is_manager(current_user) or getattr(task, "assigned_to", None) == current_user.id


def can_modify_project(project, current_user: User) -> bool:
    return is_manager(current_user)


def can_modify_team(team, current_user: User) -> bool:
    return is_manager(current_user)


# ─── Project Feature Guards ───────────────────────────────────────────────────

def get_project_settings(db: Session, project_id: int):
    """Return the ProjectSetting row for a project, or None if not found."""
    from app.models.project_setting import ProjectSetting
    return (
        db.query(ProjectSetting)
        .filter(ProjectSetting.project_id == project_id)
        .first()
    )


def require_project_feature(db: Session, project_id: int, feature: str, current_user: User | None = None) -> None:
    """Raise HTTP 403 if a project-level feature flag is disabled.

    Args:
        db: SQLAlchemy session.
        project_id: The project to check.
        feature: One of 'milestone', 'epic', 'sprint', 'task', 'timesheet'.

    A missing settings row is treated as disabled. Organisation admins bypass
    this check so they can configure legacy projects.
    """
    if current_user is not None and is_organization_admin(current_user):
        return
    settings = get_project_settings(db, project_id)
    flag_value = getattr(settings, feature, 0) if settings is not None else 0
    if not flag_value:
        readable = feature.capitalize()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{readable} feature is not enabled for this project.",
        )
