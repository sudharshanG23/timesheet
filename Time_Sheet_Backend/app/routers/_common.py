"""Shared router helpers for the Timesheet CRUD modules."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.services.permission_catalog import normalize_accessible_pages, resolve_legacy_frontend_access
from app.utils.current_org import get_current_organization_id
from app.utils.soft_delete import active_query, scope_to_org_int


def paginate_query(query, page: int, page_size: int) -> dict:
    """Run a count + sliced query and return a PaginatedResponse-compatible dict."""
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def apply_sort(query, sort_by: str, sort_order: str, allowed: dict):
    """Order a query by a validated column name."""
    col = allowed.get(sort_by)
    if col is None:
        col = next(iter(allowed.values()))
    return query.order_by(col.desc() if sort_order == "desc" else col.asc())


def current_org_id() -> int:
    return get_current_organization_id()


def org_scoped_query(db: Session, model):
    return scope_to_org_int(active_query(db, model), model, current_org_id())


def get_record_or_404(db: Session, model, record_id: int, org_scoped: bool = True):
    query = org_scoped_query(db, model) if org_scoped else active_query(db, model)
    record = query.filter(model.id == record_id).first()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{model.__name__} not found",
        )
    return record


def apply_model_updates(record: Any, values: dict[str, Any], user: Any | None = None) -> None:
    """Apply dictionary values to a model instance and set updated_at."""
    for field, value in values.items():
        setattr(record, field, value)
    record.updated_at = datetime.utcnow()
    if user is not None and hasattr(record, "updated_by"):
        record.updated_by = user.id


def set_create_timestamps(record: Any, user: Any | None = None) -> None:
    """Set created_at timestamp on a new record."""
    now = datetime.utcnow()
    record.created_at = now
    record.updated_at = now
    if user is not None and hasattr(record, "created_by"):
        record.created_by = user.id
    if user is not None and hasattr(record, "updated_by"):
        record.updated_by = user.id


def log_activity(db: Session, module: str, action: str, user: Any, meta: dict | None = None) -> None:
    """Append an ActivityLog entry for the given mutation."""
    from app.models.activity_log import ActivityLog
    from app.utils.current_org import get_current_organization_id
    values = {
        "organization_id": get_current_organization_id(),
        "module": module,
        "action": action,
        "user_id": user.id,
        "meta_value": meta,
    }
    # Legacy SQLite databases used BIGINT PRIMARY KEY for this table, which
    # does not receive SQLite's implicit rowid autoincrement behavior.
    if db.get_bind().dialect.name == "sqlite":
        from sqlalchemy import func
        values["id"] = int(db.query(func.coalesce(func.max(ActivityLog.id), 0)).scalar() or 0) + 1
    db.add(ActivityLog(
        **values,
    ))


def enrich(record: Any, **extra_fields: Any) -> dict:
    """Convert an ORM record to a dict and merge in extra computed fields.

    Usage in routers::

        return enrich(user, role_name=user.role.name if user.role else None)
    """
    data = record.__dict__.copy()
    data.pop("_sa_instance_state", None)
    data.update(extra_fields)
    return data


def enrich_client(client) -> dict:
    return enrich(
        client,
        country_name=client.country.name if client.country else None,
        created_by_name=client.creator.name if client.creator else None,
        updated_by_name=client.updater.name if client.updater else None,
    )


def enrich_department(dept) -> dict:
    return enrich(
        dept,
        category_name=dept.category.name if dept.category else None,
        parent_department_name=dept.parent_department.name if getattr(dept, "parent_department", None) else None,
        manager_name=", ".join(filter(None, [assoc.manager.name for assoc in dept.managers_assoc if assoc.manager])) if hasattr(dept, "managers_assoc") and dept.managers_assoc else (dept.manager.name if dept.manager else None),
        manager_ids=[assoc.manager_id for assoc in dept.managers_assoc] if hasattr(dept, "managers_assoc") and dept.managers_assoc else ([dept.manager_id] if getattr(dept, "manager_id", None) else []),
        created_by_name=dept.creator.name if dept.creator else None,
        updated_by_name=dept.updater.name if dept.updater else None,
        active_user_count=len([u for u in getattr(dept, "users", []) if getattr(u, "is_deleted", 0) == 0]),
        manager_names=[assoc.manager.name for assoc in dept.managers_assoc if assoc.manager] if hasattr(dept, "managers_assoc") and dept.managers_assoc else [],
    )


def enrich_user(user) -> dict:
    accessible_pages = _accessible_pages_from_role(getattr(user, "role", None))
    role_is_active = (
        user.role is not None
        and int(getattr(user.role, "is_deleted", 0) or 0) == 0
        and int(getattr(user.role, "status", 1) or 0) == 1
    )

    effective_is_admin = (
        1 if (role_is_active and getattr(user.role, "is_admin_role", 0) == 1)
        else 0
    )

    assigned_roles = []
    try:
        assignments = [
            assignment
            for assignment in getattr(user, "role_assignments", []) or []
            if (
                getattr(assignment, "is_deleted", 0) == 0
                and getattr(assignment, "status", 1) == 1
                and assignment.role
                and int(getattr(assignment.role, "is_deleted", 0) or 0) == 0
                and int(getattr(assignment.role, "status", 1) or 0) == 1
            )
        ]
        if assignments:
            for assignment in assignments:
                permissions = _permissions_from_role(assignment.role)
                assigned_roles.append({
                    "id": assignment.role.id,
                    "role_id": assignment.role.id,
                    "name": assignment.role.name,
                    "role_name": assignment.role.name,
                    "slug": assignment.role.slug,
                    "display_name": assignment.role.name,
                    "is_primary": int(getattr(assignment, "is_primary", 0) or 0) == 1,
                    "is_admin_role": getattr(assignment.role, "is_admin_role", 0),
                    "permissions": permissions,
                    "permission_keys": [p["key"] for p in permissions],
                })
        elif user.role:
            permissions = _permissions_from_role(user.role)
            assigned_roles.append({
                "id": user.role.id,
                "role_id": user.role.id,
                "name": user.role.name,
                "role_name": user.role.name,
                "slug": user.role.slug,
                "display_name": user.role.name,
                "is_primary": True,
                "is_admin_role": getattr(user.role, "is_admin_role", 0),
                "permissions": permissions,
                "permission_keys": [p["key"] for p in permissions],
            })
    except Exception:
        assigned_roles = []

    primary_role_id = next((r["role_id"] for r in assigned_roles if r.get("is_primary")), user.role_id)

    return enrich(
        user,
        role_name=user.role.name if user.role else None,
        role_slug=user.role.slug if user.role else None,
        role_ids=[r["role_id"] for r in assigned_roles],
        primary_role_id=primary_role_id,
        roles=assigned_roles,
        department_name=user.department.name if user.department else None,
        organization_name=user.organization.name if user.organization else None,
        accessible_pages=accessible_pages,
        is_admin=effective_is_admin,
        created_by_name=user.creator.name if user.creator else None,
        updated_by_name=user.updater.name if user.updater else None,
    )


def enrich_project(project) -> dict:
    return enrich(
        project,
        client_name=project.client.name if project.client else None,
        project_type_name=project.project_type.name if project.project_type else None,
        project_manager_name=project.project_manager.name if project.project_manager else None,
        created_by_name=project.creator.name if project.creator else None,
        updated_by_name=project.updater.name if project.updater else None,
        settings=project.settings.__dict__ if project.settings else None,
        member_count=len([u for u in getattr(project, "project_users", []) if getattr(u, "is_deleted", 0) == 0]),
    )


def enrich_milestone(milestone) -> dict:
    return enrich(
        milestone,
        project_name=milestone.project.name if milestone.project else None,
    )


def enrich_epic(epic) -> dict:
    return enrich(
        epic,
        project_name=epic.project.name if epic.project else None,
        sprint_name=epic.sprint.name if epic.sprint else None,
    )


def enrich_department_category(category) -> dict:
    return enrich(
        category,
        created_by_name=category.creator.name if category.creator else None,
        updated_by_name=category.updater.name if category.updater else None,
    )


def enrich_project_type(project_type) -> dict:
    return enrich(
        project_type,
        created_by_name=project_type.creator.name if project_type.creator else None,
        updated_by_name=project_type.updater.name if project_type.updater else None,
    )


def enrich_role(role) -> dict:
    permissions = _permissions_from_role(role)
    return enrich(
        role,
        created_by_name=role.creator.name if role.creator else None,
        updated_by_name=role.updater.name if role.updater else None,
        permissions=permissions,
        permission_ids=[permission["id"] for permission in permissions],
        permission_keys=[permission["key"] for permission in permissions],
    )


def _accessible_pages_from_role(role) -> list[str]:
    if role is None:
        return []
    if int(getattr(role, "is_deleted", 0) or 0) != 0 or int(getattr(role, "status", 1) or 0) != 1:
        return []

    try:
        page_assignments = [
            str(assignment.page_key).strip()
            for assignment in getattr(role, "page_access_assignments", []) or []
            if getattr(assignment, "is_deleted", 0) == 0 and getattr(assignment, "status", 1) == 1 and str(getattr(assignment, "page_key", "")).strip()
        ]
        if page_assignments:
            return normalize_accessible_pages(page_assignments)
    except Exception:
        pass

    try:
        pages = normalize_accessible_pages(getattr(role, "accessible_pages", None))
        if pages:
            return pages
    except Exception:
        pass

    return resolve_legacy_frontend_access(getattr(role, "name", None), getattr(role, "slug", None))


def _permissions_from_role(role) -> list[dict]:
    permissions = []
    try:
        assignments = [
            assignment
            for assignment in getattr(role, "role_permissions", []) or []
            if getattr(assignment, "is_deleted", 0) == 0 and getattr(assignment, "status", 1) == 1 and assignment.permission
        ]
        for assignment in assignments:
            permission = assignment.permission
            permissions.append({
                "id": permission.id,
                "key": permission.key,
                "name": permission.name,
                "display_name": permission.display_name,
                "description": permission.description,
                "resource_type": permission.resource_type,
                "action": permission.action,
                "category": permission.category,
            })
    except Exception:
        return []
    return sorted(permissions, key=lambda item: (item.get("category") or "", item.get("name") or "", item.get("key") or ""))


def enrich_task_status(status) -> dict:
    return enrich(
        status,
        created_by_name=status.creator.name if status.creator else None,
        updated_by_name=status.updater.name if status.updater else None,
    )


def _name_of(obj):
    if obj is None:
        return None
    if hasattr(obj, "name"):
        return obj.name
    return str(obj)


def enrich_task(task) -> dict:
    logged_hours = 0.0
    if hasattr(task, "task_time_logs") and task.task_time_logs:
        logged_hours += sum(
            float(log.duration or 0.0)
            for log in task.task_time_logs
            if getattr(log, "is_deleted", 0) == 0
        )
    if hasattr(task, "timesheet_entries") and task.timesheet_entries:
        logged_hours += sum(
            float(entry.hours_logged or 0.0)
            for entry in task.timesheet_entries
            if getattr(entry, "is_deleted", 0) == 0
        )
    if hasattr(task, "time_entries") and task.time_entries:
        logged_hours += sum(float(entry.hours or 0.0) for entry in task.time_entries)

    return enrich(
        task,
        project_name=_name_of(task.project),
        epic_name=_name_of(getattr(task, "epic", None)),
        sprint_name=_name_of(task.sprint),
        status_name=_name_of(task.task_status_ref),
        assigned_to_name=_name_of(task.assignee),
        created_by_name=_name_of(task.creator),
        updated_by_name=_name_of(getattr(task, "updater", None)),
        reporting_to_name=_name_of(task.reporter),
        logged_hours=logged_hours,
    )


def enrich_team(team) -> dict:
    return enrich(team)


def enrich_project_phase(phase) -> dict:
    return enrich(
        phase,
        project_name=phase.project.name if phase.project else None,
    )


def enrich_timesheet_entry(entry) -> dict:
    return enrich(
        entry,
        user_name=entry.user.name if entry.user else None,
        project_name=entry.project.name if entry.project else None,
        task_name=entry.task.name if entry.task else None,
    )


def enrich_holiday(holiday) -> dict:
    return enrich(holiday)


def enrich_sprint(sprint) -> dict:
    return enrich(
        sprint,
        project_name=sprint.project.name if sprint.project else None,
        milestone_name=sprint.milestone.name if sprint.milestone else None,
    )


def enrich_project_invite(invite) -> dict:
    return enrich(
        invite,
        project_name=invite.project.name if invite.project else None,
        user_name=invite.user.name if invite.user else None,
    )


def enrich_task_template(template) -> dict:
    return enrich(
        template,
        project_name=template.project.name if template.project else None,
    )



