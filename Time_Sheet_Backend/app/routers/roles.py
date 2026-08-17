"""Role CRUD router."""
import json
import re
import unicodedata
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Role, RolePageAccess, RolePermission, User, UserRoleAssignment
from app.routers._common import (
    apply_sort,
    current_org_id,
    enrich_role,
    log_activity,
    org_scoped_query,
    paginate_query,
    set_create_timestamps,
    apply_model_updates,
)
from app.schemas import PaginatedResponse, RoleCreate, RoleResponse, RoleUpdate
from app.services.permission_catalog import normalize_accessible_pages
from app.utils import get_current_active_user
from app.services.permission_service import PermissionService, require_permission

router = APIRouter()

# ─── Slug / Name helpers ───────────────────────────────────────────────────────

_MAX_SLUG = 150
_SLUG_FALLBACK = "role"
_MAX_NAME_LENGTH = 100
_VALID_BINARY_FLAGS = {0, 1}


def _make_slug(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip()).lower()


def _clean_role_name(name: str | None) -> str:
    cleaned = re.sub(r"\s+", " ", str(name or "").strip())
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role name is required.")
    if len(cleaned) > _MAX_NAME_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role name must be {_MAX_NAME_LENGTH} characters or fewer.",
        )
    return cleaned


def _normalize_binary_flag(value: int | bool | None, *, field_name: str, default: int | None = None) -> int | None:
    if value is None:
        return default
    try:
        normalized = int(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field_name} must be 0 or 1.") from None
    if normalized not in _VALID_BINARY_FLAGS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field_name} must be 0 or 1.")
    return normalized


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
        q = org_scoped_query(db, Role).filter(Role.slug == candidate)
        if exclude_id is not None:
            q = q.filter(Role.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{base[:_MAX_SLUG - len(str(suffix)) - 1].rstrip('-')}-{suffix}"
        suffix += 1


def _assert_name_unique(db: Session, name: str, exclude_id: int | None = None) -> None:
    slug = _make_slug(_clean_role_name(name))
    query = org_scoped_query(db, Role).filter(
        func.lower(func.trim(Role.name)) == slug
    )
    if exclude_id is not None:
        query = query.filter(Role.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f'A role named "{name.strip()}" already exists.',
        )


def _assigned_user_count(db: Session, role: Role) -> int:
    primary_role_user_ids = {
        int(user_id)
        for (user_id,) in (
            db.query(User.id)
            .filter(
                User.organization_id == role.organization_id,
                User.role_id == role.id,
                User.is_deleted == 0,
            )
            .all()
        )
    }
    assignment_user_ids = {
        int(user_id)
        for (user_id,) in (
            db.query(UserRoleAssignment.user_id)
            .filter(
                UserRoleAssignment.organization_id == role.organization_id,
                UserRoleAssignment.role_id == role.id,
                UserRoleAssignment.is_deleted == 0,
                UserRoleAssignment.status == 1,
            )
            .all()
        )
    }
    return len(primary_role_user_ids | assignment_user_ids)


def _soft_delete_role_children(db: Session, role: Role, actor_id: int | None) -> None:
    now = datetime.utcnow()
    for assignment in (
        db.query(RolePermission)
        .filter(
            RolePermission.organization_id == role.organization_id,
            RolePermission.role_id == role.id,
            RolePermission.is_deleted == 0,
        )
        .all()
    ):
        assignment.is_deleted = 1
        assignment.status = 0
        assignment.deleted_at = now
        assignment.updated_at = now
        assignment.updated_by = actor_id

    for assignment in (
        db.query(RolePageAccess)
        .filter(
            RolePageAccess.organization_id == role.organization_id,
            RolePageAccess.role_id == role.id,
            RolePageAccess.is_deleted == 0,
        )
        .all()
    ):
        assignment.is_deleted = 1
        assignment.status = 0
        assignment.deleted_at = now
        assignment.updated_at = now
        assignment.updated_by = actor_id


# ─── Sort fields ───────────────────────────────────────────────────────────────

_ROLE_SORT_FIELDS = {
    "name": Role.name,
    "status": Role.status,
    "created_at": Role.created_at,
    "id": Role.id,
}


# ─── Base query (all org roles, with eager-loads) ─────────────────────────────

def _role_query(db: Session):
    return org_scoped_query(db, Role).options(
        joinedload(Role.creator),
        joinedload(Role.updater),
        joinedload(Role.page_access_assignments),
        joinedload(Role.role_permissions).joinedload(RolePermission.permission),
    )


# ─── Enrichment helper ────────────────────────────────────────────────────────

def _enrich_role_with_permissions(db: Session, role: Role) -> dict:
    data = enrich_role(role)
    permissions = PermissionService(db).get_role_permissions(int(role.id))
    accessible_pages = PermissionService(db).get_role_frontend_access(int(role.id))
    data["accessible_pages"] = json.dumps(accessible_pages)
    data["permissions"] = permissions
    data["permission_ids"] = [p["id"] for p in permissions]
    data["permission_keys"] = [p["key"] for p in permissions]
    return data


def _normalize_accessible_pages_json(value) -> str:
    try:
        return json.dumps(normalize_accessible_pages(value, strict=True))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# ─── Sync permissions helper ───────────────────────────────────────────────────

def _sync_permissions(
    db: Session,
    role: Role,
    permission_keys: list[str] | None,
    permission_ids: list[int] | None,
    actor_id: int | None,
) -> None:
    """Sync RolePermission rows when keys or ids are provided in the payload."""
    has_keys = permission_keys is not None
    has_ids = permission_ids is not None
    if not has_keys and not has_ids:
        return  # caller passed neither → leave existing permissions intact
    svc = PermissionService(db)
    try:
        svc.set_role_permissions(
            role_id=int(role.id),
            permission_names=permission_keys if has_keys else None,
            permission_ids=permission_ids if has_ids else None,
            actor_id=actor_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


def _sync_frontend_access(
    db: Session,
    role: Role,
    accessible_pages,
    actor_id: int | None,
) -> None:
    if accessible_pages is None:
        return
    try:
        PermissionService(db).set_role_frontend_access(
            role_id=int(role.id),
            page_keys=normalize_accessible_pages(accessible_pages, strict=True),
            actor_id=actor_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# ─── Endpoints ─────────────────────────────────────────────────────────────────


@router.get("", response_model=PaginatedResponse[RoleResponse])
def list_roles(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=500),
    sort_by: str = Query("name"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    search: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = require_permission("role.view"),
):
    q = _role_query(db)
    if search:
        from sqlalchemy.orm import aliased
        CreatorAlias = aliased(User)
        q = q.outerjoin(CreatorAlias, Role.created_by == CreatorAlias.id)
        q = q.filter(
            (Role.name.ilike(f"%{search}%")) |
            (CreatorAlias.name.ilike(f"%{search}%"))
        )
    q = apply_sort(q, sort_by, sort_order, _ROLE_SORT_FIELDS)
    result = paginate_query(q, page, page_size)
    result["items"] = [_enrich_role_with_permissions(db, r) for r in result["items"]]
    return result


@router.get("/{role_id}", response_model=RoleResponse)
def get_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("role.view"),
):
    role = _role_query(db).filter(Role.id == role_id).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")
    return _enrich_role_with_permissions(db, role)


@router.post("", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("role.create"),
):
    role_name = _clean_role_name(payload.name)
    role_status = _normalize_binary_flag(payload.status, field_name="status", default=1)
    is_admin_role = _normalize_binary_flag(payload.is_admin_role, field_name="is_admin_role", default=0)

    _assert_name_unique(db, role_name)

    slug = _generate_unique_slug(db, role_name)

    role = Role(
        organization_id=current_org_id(),
        name=role_name,
        slug=slug,
        accessible_pages=_normalize_accessible_pages_json(payload.accessible_pages),
        is_admin_role=is_admin_role,
        status=role_status,
    )
    set_create_timestamps(role, current_user)
    db.add(role)
    db.flush()  # get role.id without a full commit

    _sync_permissions(db, role, payload.permission_keys, payload.permission_ids, current_user.id)
    _sync_frontend_access(db, role, payload.accessible_pages, current_user.id)

    db.commit()
    db.refresh(role)

    log_activity(db, "roles", "created", current_user, {"role_id": role.id, "name": role.name})
    db.commit()

    # Re-query with eager-loads for the response
    role = _role_query(db).filter(Role.id == role.id).first()
    return _enrich_role_with_permissions(db, role)


@router.put("/{role_id}", response_model=RoleResponse)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = require_permission("role.edit"),
):
    role = _role_query(db).filter(Role.id == role_id).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    updates: dict = {}

    if payload.name is not None:
        role_name = _clean_role_name(payload.name)
        _assert_name_unique(db, role_name, exclude_id=role_id)
        new_slug = _generate_unique_slug(db, role_name, exclude_id=role_id)
        updates["name"] = role_name
        updates["slug"] = new_slug

    if payload.accessible_pages is not None:
        updates["accessible_pages"] = _normalize_accessible_pages_json(payload.accessible_pages)

    if payload.is_admin_role is not None:
        updates["is_admin_role"] = _normalize_binary_flag(payload.is_admin_role, field_name="is_admin_role")

    if payload.status is not None:
        updates["status"] = _normalize_binary_flag(payload.status, field_name="status")

    if updates:
        apply_model_updates(role, updates, current_user)

    _sync_permissions(db, role, payload.permission_keys, payload.permission_ids, current_user.id)
    _sync_frontend_access(db, role, payload.accessible_pages, current_user.id)

    db.commit()
    db.refresh(role)

    log_activity(db, "roles", "updated", current_user, {"role_id": role.id, "name": role.name})
    db.commit()

    role = _role_query(db).filter(Role.id == role_id).first()
    return _enrich_role_with_permissions(db, role)


@router.delete("/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(
    role_id: int,
    db: Session = Depends(get_db),
    current_user: User = require_permission("role.delete"),
):
    role = org_scoped_query(db, Role).filter(Role.id == role_id).first()
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    # Prevent deletion of a role that is still assigned to active users through
    # either the primary user.role_id column or role assignment compatibility rows.
    active_user_count = _assigned_user_count(db, role)
    if active_user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot delete role '{role.name}': {active_user_count} user(s) are currently assigned to it.",
        )

    _soft_delete_role_children(db, role, current_user.id)
    role.is_deleted = 1
    role.deleted_at = datetime.utcnow()
    role.status = 0
    role.updated_by = current_user.id
    log_activity(db, "roles", "deleted", current_user, {"role_id": role_id, "name": role.name})
    db.commit()
