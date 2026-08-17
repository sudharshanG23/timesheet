"""
Permissions and Roles API Router.
Manages role-based access control and permissions.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from app.database import get_db
from app.services.permission_catalog import resolve_canonical_role_key
from app.utils import get_current_active_user
from app.routers._common import log_activity
from app.services.permission_service import PermissionService, require_permission


router = APIRouter(tags=["Permissions & Roles"])


class RoleCreate(BaseModel):
    name: str
    display_name: str
    description: str
    level: str = "user"
    permission_names: List[str]
    workspace_id: Optional[str] = None


class RoleAssign(BaseModel):
    user_id: str
    role_id: str
    scope_type: Optional[str] = None
    scope_id: Optional[str] = None
    valid_until: Optional[datetime] = None
    is_primary: bool = False


class ResourcePermissionGrant(BaseModel):
    user_id: str
    resource_type: str
    resource_id: str
    actions: List[str]
    expires_at: Optional[datetime] = None


# ==================== Permissions ====================

@router.get("")
async def list_permissions(
    db: Session = Depends(get_db),
    current_user = require_permission("permission.view")
):
    """List all available permissions."""
    service = PermissionService(db)
    return service.get_all_permissions()


@router.get("/matrix")
async def get_permission_matrix(
    db: Session = Depends(get_db),
    current_user = require_permission("permission.view")
):
    """Return permission matrix metadata for the role editor UI."""
    service = PermissionService(db)
    return service.get_permission_matrix()


@router.get("/my-permissions")
async def get_my_permissions(
    scope_type: Optional[str] = None,
    scope_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Get permissions for the current user."""
    service = PermissionService(db)
    return {
        "user_id": current_user.id,
        "permissions": service.get_user_permissions(
            current_user.id,
            scope_type=scope_type,
            scope_id=scope_id
        )
    }


@router.get("/check/{permission}")
async def check_permission(
    permission: str,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Check if current user has a specific permission."""
    service = PermissionService(db)
    has_permission = service.has_permission(
        user_id=current_user.id,
        permission=permission,
        resource_type=resource_type,
        resource_id=resource_id
    )
    return {
        "permission": permission,
        "granted": has_permission
    }


# ==================== Roles ====================

@router.get("/roles")
async def list_roles(
    workspace_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user = require_permission("role.view")
):
    """List all roles."""
    service = PermissionService(db)
    return service.get_all_roles(workspace_id=workspace_id)


@router.post("/roles")
async def create_role(
    role: RoleCreate,
    db: Session = Depends(get_db),
    current_user = require_permission("role.create")
):
    """Compatibility wrapper around the primary /api/roles create flow."""
    from app.models import Role
    from app.routers._common import current_org_id, set_create_timestamps
    from app.routers.roles import _generate_unique_slug, _assert_name_unique, _sync_permissions, _enrich_role_with_permissions
    
    _assert_name_unique(db, role.name)
    slug = _generate_unique_slug(db, role.name)
    
    new_role = Role(
        organization_id=current_org_id(),
        name=role.name.strip(),
        slug=slug,
        accessible_pages="[]",
        is_admin_role=1 if resolve_canonical_role_key(role_name=role.name, role_slug=slug) == "system-admin" else 0,
        status=1,
    )
    set_create_timestamps(new_role, current_user)
    db.add(new_role)
    db.flush()
    
    _sync_permissions(db, new_role, role.permission_names, None, current_user.id)
    db.commit()
    db.refresh(new_role)
    
    log_activity(db, "roles", "created", current_user, {"role_id": new_role.id, "name": new_role.name})
    db.commit()
    
    return _enrich_role_with_permissions(db, new_role)


@router.get("/roles/my-roles")
async def get_my_roles(
    scope_type: Optional[str] = None,
    scope_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Get roles for the current user."""
    service = PermissionService(db)
    return service.get_user_roles(
        current_user.id,
        scope_type=scope_type,
        scope_id=scope_id
    )


# ==================== Role Assignments ====================

@router.post("/roles/assign")
async def assign_role(
    assignment: RoleAssign,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Assign a role to a user."""
    service = PermissionService(db)
    
    # Check if user has permission
    if not service.has_permission(current_user.id, "role.edit"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    result = service.assign_role(
        user_id=assignment.user_id,
        role_id=assignment.role_id,
        assigned_by=current_user.id,
        scope_type=assignment.scope_type,
        scope_id=assignment.scope_id,
        valid_until=assignment.valid_until,
        is_primary=assignment.is_primary,
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    log_activity(db, "Roles", "assign", current_user, {"user_id": assignment.user_id, "role_id": assignment.role_id, "scope_type": assignment.scope_type, "scope_id": assignment.scope_id})
    return result


@router.delete("/roles/revoke")
async def revoke_role(
    assignment: RoleAssign,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Revoke a role from a user."""
    service = PermissionService(db)
    
    if not service.has_permission(current_user.id, "role.edit"):
        raise HTTPException(status_code=403, detail="Permission denied")
    
    result = service.revoke_role(
        user_id=assignment.user_id,
        role_id=assignment.role_id,
        revoked_by=current_user.id,
        scope_type=assignment.scope_type,
        scope_id=assignment.scope_id
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    
    log_activity(db, "Roles", "revoke", current_user, {"user_id": assignment.user_id, "role_id": assignment.role_id, "scope_type": assignment.scope_type, "scope_id": assignment.scope_id})
    return result


# ==================== Resource Permissions ====================

@router.post("/resources/grant")
async def grant_resource_permission(
    grant: ResourcePermissionGrant,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Direct grants are disabled by the fixed RBAC policy."""
    raise HTTPException(status_code=409, detail="Custom access grants are disabled")


@router.delete("/resources/revoke")
async def revoke_resource_permission(
    user_id: str,
    resource_type: str,
    resource_id: str,
    actions: Optional[List[str]] = None,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Direct grants are disabled by the fixed RBAC policy."""
    raise HTTPException(status_code=409, detail="Custom access grants are disabled")
