"""DB-backed organization RBAC service."""
from __future__ import annotations

import logging
import json
import re
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import and_, exists, or_
from sqlalchemy.orm import Session, joinedload

from app.services.permission_catalog import (
    DEFAULT_PERMISSION_CATALOG,
    expand_inherited_permission_keys,
    get_permission_matrix,
    normalize_accessible_pages,
    resolve_canonical_role_key,
    resolve_legacy_frontend_access,
)

logger = logging.getLogger(__name__)

_WILDCARD = "*"


def _permission_matches(grants: set[str], requested: str) -> bool:
    if _WILDCARD in grants or requested in grants:
        return True
    if "." in requested:
        resource = requested.split(".", 1)[0]
        return f"{resource}.*" in grants
    return False


def _permission_to_dict(permission) -> dict[str, Any]:
    return {
        "id": permission.id,
        "key": permission.key,
        "name": permission.name,
        "display_name": permission.display_name,
        "description": permission.description,
        "resource_type": permission.resource_type,
        "action": permission.action,
        "category": permission.category,
    }


def _role_to_dict(role, permissions: list[dict[str, Any]] | None = None, is_primary: bool | None = None) -> dict[str, Any]:
    data = {
        "id": role.id,
        "role_id": role.id,
        "name": role.name,
        "role_name": role.name,
        "slug": role.slug,
        "display_name": role.name,
        "description": None,
        "level": "user",
        "is_system": False,
        "is_default": False,
        "is_admin_role": getattr(role, "is_admin_role", 0),
        "accessible_pages": getattr(role, "accessible_pages", "[]"),
        "permissions": permissions or [],
        "permission_keys": [p["key"] for p in permissions or []],
    }
    if is_primary is not None:
        data["is_primary"] = is_primary
    return data


def _role_is_active(role) -> bool:
    if role is None:
        return False
    return int(getattr(role, "is_deleted", 0) or 0) == 0 and int(getattr(role, "status", 1) or 0) == 1


class PermissionService:
    """Permission service backed by role_permissions and user_role_assignments."""

    def __init__(self, db: Session):
        self.db = db

    def ensure_permission_catalog(self) -> None:
        """Seed default permissions in DB sessions that did not run startup repairs."""
        from app.models.permission import Permission

        for item in DEFAULT_PERMISSION_CATALOG:
            permission = (
                self.db.query(Permission)
                .filter(Permission.key == item["key"], Permission.is_deleted == 0)
                .first()
            )
            if permission:
                for field in ("name", "display_name", "description", "resource_type", "action", "category"):
                    if not getattr(permission, field, None):
                        setattr(permission, field, item[field])
                continue
            self.db.add(Permission(**item, status=1, is_deleted=0, created_at=datetime.utcnow(), updated_at=datetime.utcnow()))
        self.db.flush()

    def _active_user(self, user_id):
        from app.models import Role, RolePageAccess, RolePermission, User

        return (
            self.db.query(User)
            .options(
                joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
                joinedload(User.role).joinedload(Role.page_access_assignments),
            )
            .filter(User.id == user_id, User.is_deleted == 0)
            .first()
        )

    def _active_assignments(self, user_id):
        from app.models import UserRoleAssignment

        return (
            self.db.query(UserRoleAssignment)
            .options(joinedload(UserRoleAssignment.role))
            .filter(
                UserRoleAssignment.user_id == user_id,
                UserRoleAssignment.is_deleted == 0,
                UserRoleAssignment.status == 1,
            )
            .all()
        )

    def _role_ids_for_user(self, user) -> list[int]:
        # Global permissions come from all assigned roles
        assignments = self._active_assignments(user.id)
        role_ids = []
        for a in assignments:
            if _role_is_active(a.role):
                role_ids.append(int(a.role_id))
        if not role_ids and _role_is_active(getattr(user, "role", None)):
            role_ids = [int(user.role_id)] if user.role_id is not None else []
        return role_ids

    def _primary_role(self, user):
        assignments = self._active_assignments(user.id)
        primary = next((a.role for a in assignments if int(a.is_primary or 0) == 1 and _role_is_active(a.role)), None)
        fallback = user.role if _role_is_active(getattr(user, "role", None)) else None
        return primary or fallback

    def _is_admin_user(self, user) -> bool:
        primary_role = self._primary_role(user)
        if int(getattr(user, "is_admin", 0) or 0) == 1:
            assigned_role = getattr(user, "role", None)
            return assigned_role is None or _role_is_active(assigned_role)
        flag = getattr(primary_role, "is_admin_role", 0) if primary_role else 0
        return isinstance(flag, (int, bool)) and int(flag) == 1

    def has_permission(
        self,
        user_id,
        permission: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
    ) -> bool:
        from app.models import Permission, RolePermission

        user = self._active_user(user_id)
        if not user:
            return False
        if self._is_admin_user(user):
            return True

        role_ids = self._role_ids_for_user(user)
        if not role_ids:
            return False

        grants = {
            key
            for (key,) in (
                self.db.query(Permission.key)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .filter(
                    RolePermission.organization_id == user.organization_id,
                    RolePermission.role_id.in_(role_ids),
                    RolePermission.is_deleted == 0,
                    RolePermission.status == 1,
                    Permission.is_deleted == 0,
                    Permission.status == 1,
                )
                .all()
            )
            if key
        }
        return _permission_matches(grants, permission)

    def get_user_permissions(
        self,
        user_id,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
    ) -> list[str]:
        from app.models import Permission, RolePermission

        user = self._active_user(user_id)
        if not user:
            return []
        if self._is_admin_user(user):
            return [_WILDCARD]
        role_ids = self._role_ids_for_user(user)
        if not role_ids:
            return []
        keys = {
            key
            for (key,) in (
                self.db.query(Permission.key)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .filter(
                    RolePermission.organization_id == user.organization_id,
                    RolePermission.role_id.in_(role_ids),
                    RolePermission.is_deleted == 0,
                    RolePermission.status == 1,
                    Permission.is_deleted == 0,
                    Permission.status == 1,
                )
                .all()
            )
            if key
        }
        return sorted(keys)

    def get_role_permissions(self, role_id: int) -> list[dict[str, Any]]:
        from app.models import Permission, RolePermission

        permissions = (
            self.db.query(Permission)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .filter(
                RolePermission.role_id == role_id,
                RolePermission.is_deleted == 0,
                RolePermission.status == 1,
                Permission.is_deleted == 0,
                Permission.status == 1,
            )
            .order_by(Permission.category, Permission.name)
            .all()
        )
        return [_permission_to_dict(permission) for permission in permissions]

    def get_role_frontend_access(self, role_id: int) -> list[str]:
        from app.models import Role, RolePageAccess

        role = self.db.query(Role).filter(Role.id == role_id, Role.is_deleted == 0).first()
        if not role:
            return []

        page_keys = [
            str(page_key).strip()
            for (page_key,) in (
                self.db.query(RolePageAccess.page_key)
                .filter(
                    RolePageAccess.role_id == role_id,
                    RolePageAccess.is_deleted == 0,
                    RolePageAccess.status == 1,
                )
                .all()
            )
            if str(page_key).strip()
        ]
        if page_keys:
            return normalize_accessible_pages(page_keys)

        raw_pages = getattr(role, "accessible_pages", None)
        normalized = normalize_accessible_pages(raw_pages)
        if normalized:
            return normalized

        return resolve_legacy_frontend_access(getattr(role, "name", None), getattr(role, "slug", None))

    def get_user_roles(
        self,
        user_id,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        user = self._active_user(user_id)
        if not user:
            return []
        assignments = self._active_assignments(user.id)
        if assignments:
            roles = []
            for a in assignments:
                if _role_is_active(a.role):
                    roles.append(_role_to_dict(a.role, self.get_role_permissions(int(a.role_id)), is_primary=int(a.is_primary or 0) == 1))
            return roles
        if user.role and _role_is_active(user.role):
            return [_role_to_dict(user.role, self.get_role_permissions(int(user.role_id)), is_primary=True)]
        return []

    def get_all_permissions(self) -> list[dict[str, Any]]:
        from app.models.permission import Permission

        self.ensure_permission_catalog()
        self.db.commit()
        permissions = (
            self.db.query(Permission)
            .filter(Permission.is_deleted == 0)
            .order_by(Permission.category, Permission.name)
            .all()
        )
        return [_permission_to_dict(permission) for permission in permissions]

    def get_all_roles(self, workspace_id: Optional[str] = None) -> list[dict[str, Any]]:
        from app.models.role import Role
        from app.utils.current_org import get_current_organization_id

        org_id = get_current_organization_id()
        roles = (
            self.db.query(Role)
            .filter(
                Role.organization_id == org_id,
                Role.is_deleted == 0,
                Role.status == 1,
            )
            .order_by(Role.name)
            .all()
        )
        payload = []
        for role in roles:
            item = _role_to_dict(role, self.get_role_permissions(int(role.id)))
            item["accessible_pages"] = json.dumps(self.get_role_frontend_access(int(role.id)))
            payload.append(item)
        return payload

    def get_permission_matrix(self) -> dict[str, Any]:
        return get_permission_matrix()

    def _resolve_permissions(self, permission_names: list[str] | None = None, permission_ids: list[int] | None = None):
        from app.models import Permission

        self.ensure_permission_catalog()
        normalized_names = sorted({str(name).strip() for name in (permission_names or []) if str(name).strip()})
        normalized_ids = sorted({
            int(permission_id)
            for permission_id in (permission_ids or [])
            if permission_id is not None and str(permission_id).strip()
        })
        query = self.db.query(Permission).filter(Permission.is_deleted == 0)
        clauses = []
        if normalized_names:
            clauses.append(Permission.key.in_(normalized_names))
        if normalized_ids:
            clauses.append(Permission.id.in_(normalized_ids))
        if not clauses:
            return []
        permissions = query.filter(or_(*clauses)).all()

        found_names = {str(permission.key).strip() for permission in permissions if permission.key}
        found_ids = {int(permission.id) for permission in permissions}
        missing_names = [name for name in normalized_names if name not in found_names]
        missing_ids = [permission_id for permission_id in normalized_ids if permission_id not in found_ids]
        if missing_names or missing_ids:
            parts: list[str] = []
            if missing_names:
                parts.append(f"Unknown permission keys: {', '.join(missing_names)}")
            if missing_ids:
                parts.append(f"Unknown permission ids: {', '.join(str(permission_id) for permission_id in missing_ids)}")
            raise ValueError(". ".join(parts))

        return permissions

    def set_role_permissions(
        self,
        role_id: int,
        permission_names: list[str] | None = None,
        permission_ids: list[int] | None = None,
        actor_id: int | None = None,
    ) -> None:
        from app.models import Role, RolePermission

        role = self.db.query(Role).filter(Role.id == role_id, Role.is_deleted == 0).first()
        if not role:
            raise ValueError("Role not found")
        permissions = self._resolve_permissions(permission_names, permission_ids)
        normalized_keys = expand_inherited_permission_keys([str(permission.key) for permission in permissions if permission.key])
        if normalized_keys:
            permissions = self._resolve_permissions(permission_names=normalized_keys, permission_ids=None)
        desired_ids = {int(permission.id) for permission in permissions}
        existing = (
            self.db.query(RolePermission)
            .filter(
                RolePermission.organization_id == role.organization_id,
                RolePermission.role_id == role_id,
                RolePermission.is_deleted == 0,
            )
            .all()
        )
        existing_by_permission = {int(item.permission_id): item for item in existing}
        now = datetime.utcnow()
        for permission_id, assignment in existing_by_permission.items():
            if permission_id not in desired_ids:
                assignment.is_deleted = 1
                assignment.status = 0
                assignment.deleted_at = now
                assignment.updated_at = now
                assignment.updated_by = actor_id
        for permission_id in desired_ids:
            if permission_id in existing_by_permission:
                continue
            self.db.add(RolePermission(
                organization_id=role.organization_id,
                role_id=role_id,
                permission_id=permission_id,
                status=1,
                is_deleted=0,
                created_at=now,
                updated_at=now,
                created_by=actor_id,
                updated_by=actor_id,
            ))

    def set_role_frontend_access(
        self,
        role_id: int,
        page_keys: list[str] | None = None,
        actor_id: int | None = None,
    ) -> list[str]:
        from app.models import Role, RolePageAccess

        role = self.db.query(Role).filter(Role.id == role_id, Role.is_deleted == 0).first()
        if not role:
            raise ValueError("Role not found")

        normalized_pages = normalize_accessible_pages(page_keys or [], strict=True)
        existing = (
            self.db.query(RolePageAccess)
            .filter(
                RolePageAccess.organization_id == role.organization_id,
                RolePageAccess.role_id == role_id,
                RolePageAccess.is_deleted == 0,
            )
            .all()
        )
        existing_by_page = {str(item.page_key): item for item in existing}
        desired = set(normalized_pages)
        now = datetime.utcnow()

        for page_key, assignment in existing_by_page.items():
            if page_key not in desired:
                assignment.is_deleted = 1
                assignment.status = 0
                assignment.deleted_at = now
                assignment.updated_at = now
                assignment.updated_by = actor_id

        for page_key in desired:
            assignment = existing_by_page.get(page_key)
            if assignment:
                assignment.status = 1
                assignment.updated_at = now
                assignment.updated_by = actor_id
                continue
            self.db.add(RolePageAccess(
                organization_id=role.organization_id,
                role_id=role_id,
                page_key=page_key,
                status=1,
                is_deleted=0,
                created_at=now,
                updated_at=now,
                created_by=actor_id,
                updated_by=actor_id,
            ))

        role.accessible_pages = json.dumps(normalized_pages)
        role.updated_at = now
        role.updated_by = actor_id
        return normalized_pages

    def get_user_accessible_pages(self, user_id: int) -> list[str]:
        from app.models import Role

        user = self._active_user(user_id)
        if not user:
            return []

        role_ids = self._role_ids_for_user(user)
        if not role_ids:
            if self._is_admin_user(user):
                return normalize_accessible_pages(resolve_legacy_frontend_access("System Admin", "system-admin"))
            return []

        roles = (
            self.db.query(Role)
            .filter(
                Role.organization_id == user.organization_id,
                Role.id.in_(role_ids),
                Role.is_deleted == 0,
                Role.status == 1,
            )
            .all()
        )
        combined: set[str] = set()
        for role in roles:
            combined.update(self.get_role_frontend_access(int(role.id)))
        if combined:
            return sorted(combined)
        if self._is_admin_user(user):
            primary_role = self._primary_role(user)
            return normalize_accessible_pages(
                resolve_legacy_frontend_access(
                    getattr(primary_role, "name", None),
                    getattr(primary_role, "slug", None),
                )
            )
        return sorted(combined)

    def create_role(
        self,
        name: str,
        display_name: str,
        description: str,
        level: str,
        permission_names: list[str],
        created_by,
        workspace_id: Optional[str] = None,
    ) -> dict[str, Any]:
        from app.models import Role
        from app.routers.roles import _generate_unique_slug, _assert_name_unique, _sync_permissions
        try:
            _assert_name_unique(self.db, name)
            slug = _generate_unique_slug(self.db, name)
            role = Role(
                organization_id=created_by.organization_id,
                name=name.strip(),
                slug=slug,
                accessible_pages="[]",
                is_admin_role=1 if resolve_canonical_role_key(role_name=name, role_slug=slug) == "system-admin" else 0,
                status=1,
            )
            from app.routers._common import set_create_timestamps
            set_create_timestamps(role, created_by)
            self.db.add(role)
            self.db.flush()
            _sync_permissions(self.db, role, permission_names, None, created_by.id)
            self.db.commit()
            return {"success": True, "role_id": role.id}
        except Exception as exc:
            self.db.rollback()
            return {"success": False, "error": str(exc)}

    def set_user_roles(
        self,
        user,
        role_ids: list[int],
        primary_role_id: int | None = None,
        actor_id: int | None = None,
    ) -> None:
        from app.models import Role, UserRoleAssignment

        normalized = []
        for role_id in role_ids:
            try:
                value = int(role_id)
            except (TypeError, ValueError):
                continue
            if value not in normalized:
                normalized.append(value)
        if primary_role_id is None:
            primary_role_id = normalized[0] if normalized else None
        if primary_role_id is None:
            raise ValueError("A user must have exactly one role")

        valid_roles = (
            self.db.query(Role)
            .filter(
                Role.organization_id == user.organization_id,
                Role.id.in_(normalized or [-1]),
                Role.is_deleted == 0,
                Role.status == 1,
            )
            .all()
        )
        valid_role_ids = {int(role.id) for role in valid_roles}
        if normalized and len(valid_role_ids) != len(set(normalized)):
            raise ValueError("One or more role IDs are invalid")

        now = datetime.utcnow()
        existing = (
            self.db.query(UserRoleAssignment)
            .filter(
                UserRoleAssignment.organization_id == user.organization_id,
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.is_deleted == 0,
            )
            .all()
        )
        existing_by_role = {int(item.role_id): item for item in existing}

        for role_id, assignment in existing_by_role.items():
            if role_id not in valid_role_ids:
                assignment.is_deleted = 1
                assignment.status = 0
                assignment.deleted_at = now
                assignment.updated_at = now
                assignment.updated_by = actor_id
            else:
                assignment.is_primary = 1 if role_id == primary_role_id else 0
                assignment.updated_at = now
                assignment.updated_by = actor_id

        for role_id in valid_role_ids:
            if role_id in existing_by_role:
                continue
            self.db.add(UserRoleAssignment(
                organization_id=user.organization_id,
                user_id=user.id,
                role_id=role_id,
                is_primary=1 if role_id == primary_role_id else 0,
                status=1,
                is_deleted=0,
                created_at=now,
                updated_at=now,
                created_by=actor_id,
                updated_by=actor_id,
            ))

        if primary_role_id is not None:
            primary_role = next((role for role in valid_roles if int(role.id) == int(primary_role_id)), None)
            if primary_role is None:
                raise ValueError("Invalid primary role")
            user.role_id = primary_role.id
            user.user_roles = primary_role.id
            user.is_admin = 1 if int(getattr(primary_role, "is_admin_role", 0) or 0) == 1 else 0

    def assign_role(
        self,
        user_id,
        role_id,
        assigned_by,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
        valid_until: Optional[datetime] = None,
        is_primary: bool = False,
    ) -> dict[str, Any]:
        from app.models import User

        try:
            user_id_int = int(user_id)
            role_id_int = int(role_id)
        except (TypeError, ValueError):
            return {"success": False, "error": "Invalid user_id or role_id"}

        user = self.db.query(User).filter(User.id == user_id_int, User.is_deleted == 0).first()
        if not user:
            return {"success": False, "error": "User not found"}
        try:
            self.set_user_roles(user, [role_id_int], primary_role_id=role_id_int, actor_id=assigned_by)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}
        self.db.commit()
        return {"success": True, "user_role_id": f"{user_id_int}:{role_id_int}"}

    def revoke_role(
        self,
        user_id,
        role_id,
        revoked_by,
        scope_type: Optional[str] = None,
        scope_id: Optional[str] = None,
    ) -> dict[str, Any]:
        from app.models import User

        try:
            user_id_int = int(user_id)
            role_id_int = int(role_id)
        except (TypeError, ValueError):
            return {"success": False, "error": "Invalid user_id or role_id"}

        user = self.db.query(User).filter(User.id == user_id_int, User.is_deleted == 0).first()
        if not user:
            return {"success": False, "error": "User not found"}
        return {"success": False, "error": "Roles cannot be revoked; replace the user's role instead"}

    def grant_resource_permission(
        self,
        user_id,
        resource_type: str,
        resource_id: str,
        actions: list[str],
        granted_by,
        expires_at: Optional[datetime] = None,
    ) -> dict[str, Any]:
        logger.info(
            "grant_resource_permission called (reserved for future user_permissions): user=%s resource=%s/%s actions=%s",
            user_id, resource_type, resource_id, actions,
        )
        return {"success": True, "permission_id": None, "note": "User-level resource permissions are not implemented in v1."}

    def revoke_resource_permission(
        self,
        user_id,
        resource_type: str,
        resource_id: str,
        revoked_by,
        actions: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        return {"success": True}

    def clear_cache(self):
        pass


def require_permission(permission: str):
    """FastAPI dependency factory: raises 403 if user lacks the given permission."""
    from fastapi import Depends, HTTPException
    from app.database import get_db
    from app.utils import get_current_active_user

    def dependency(
        current_user=Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ):
        service = PermissionService(db)
        if not service.has_permission(current_user.id, permission):
            raise HTTPException(status_code=403, detail=f"Permission denied: {permission}")
        return current_user

    return Depends(dependency)
