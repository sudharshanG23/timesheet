"""Shared helpers for project membership reporting-manager rules."""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models import ProjectUser, Role, User
from app.services.permission_catalog import resolve_canonical_role_key
from app.utils.role_guards import is_organization_admin

PROJECT_USER_ROLE_KEY = "employee"
PROJECT_ADMIN_ROLE_KEY = "project-manager"
REPORTING_TO_REQUIRED_DETAIL = "Reporting To is required for Employee memberships"
REPORTING_TO_INVALID_DETAIL = "Reporting To must be an active System Admin or Project Manager for this project"


def normalize_project_membership_role_key(value: str | None) -> str | None:
    if not value:
        return None
    normalized = resolve_canonical_role_key(role_name=value, role_slug=value)
    if normalized == "system-admin":
        return PROJECT_ADMIN_ROLE_KEY
    if normalized == PROJECT_ADMIN_ROLE_KEY:
        return PROJECT_ADMIN_ROLE_KEY
    if normalized == PROJECT_USER_ROLE_KEY:
        return PROJECT_USER_ROLE_KEY
    return None


def project_role_requires_reporting_to(role_key: str | None) -> bool:
    return normalize_project_membership_role_key(role_key) == PROJECT_USER_ROLE_KEY


def _normalized_role_name(value: str | None) -> str:
    return (value or "").strip().lower()


def effective_project_membership_role_key(role: Role | None) -> str:
    if role is None:
        return PROJECT_USER_ROLE_KEY
    canonical = resolve_canonical_role_key(
        role_name=getattr(role, "name", None),
        role_slug=getattr(role, "slug", None),
        is_admin_role=getattr(role, "is_admin_role", 0),
    )
    if canonical in {"system-admin", PROJECT_ADMIN_ROLE_KEY}:
        return PROJECT_ADMIN_ROLE_KEY
    return PROJECT_USER_ROLE_KEY


def _reporting_role_label(user: User, *, fallback: str | None = None) -> str:
    role_name = getattr(getattr(user, "role", None), "name", None)
    return role_name or fallback or "Eligible Manager"


def _eligible_reporting_manager_map(
    db: Session,
    *,
    project_id: int,
    organization_id: int,
) -> dict[int, dict[str, Any]]:
    candidates: dict[int, dict[str, Any]] = {}

    active_users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(
            User.organization_id == organization_id,
            User.is_deleted == 0,
            User.status == 1,
        )
        .all()
    )

    for user in active_users:
        if is_organization_admin(user):
            candidates[int(user.id)] = {
                "id": int(user.id),
                "name": (user.full_name or user.name or user.email or f"User {user.id}").strip(),
                "role_name": _reporting_role_label(user, fallback="System Admin"),
            }
            continue

    project_admin_memberships = (
        db.query(ProjectUser, User, Role)
        .join(User, User.id == ProjectUser.user_id)
        .join(Role, Role.id == ProjectUser.role_id)
        .filter(
            ProjectUser.organization_id == organization_id,
            ProjectUser.project_id == project_id,
            ProjectUser.is_deleted == 0,
            ProjectUser.status == 1,
            User.is_deleted == 0,
            User.status == 1,
            Role.is_deleted == 0,
        )
        .all()
    )

    for membership, user, role in project_admin_memberships:
        if effective_project_membership_role_key(role) != PROJECT_ADMIN_ROLE_KEY:
            continue
        candidates.setdefault(
            int(user.id),
            {
                "id": int(user.id),
                "name": (user.full_name or user.name or user.email or f"User {user.id}").strip(),
                "role_name": "Project Manager",
            },
        )

    return dict(sorted(candidates.items(), key=lambda item: item[1]["name"].lower()))


def list_reporting_manager_options(
    db: Session,
    *,
    project_id: int,
    organization_id: int,
) -> list[dict[str, Any]]:
    return list(_eligible_reporting_manager_map(db, project_id=project_id, organization_id=organization_id).values())


def validate_reporting_to_user(
    db: Session,
    *,
    project_id: int,
    organization_id: int,
    reporting_to: int | None,
    project_role_key: str | None,
) -> int | None:
    if reporting_to is None:
        if project_role_requires_reporting_to(project_role_key):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=REPORTING_TO_REQUIRED_DETAIL)
        return None

    candidates = _eligible_reporting_manager_map(db, project_id=project_id, organization_id=organization_id)
    if int(reporting_to) not in candidates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=REPORTING_TO_INVALID_DETAIL)

    return int(reporting_to)
