"""System-wide statistics and management endpoints — super admin only."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import Optional
from pydantic import BaseModel

from app.database import get_db
from app.models import User
from app.models.organization import Organization
from app.utils.security import get_current_active_user
from app.utils.tenant import is_super_admin

router = APIRouter(prefix="/api/system", tags=["system"])


class UpdateUserStatusRequest(BaseModel):
    user_status: str


def _require_super_admin(current_user: User):
    if not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Super admin access required")


@router.get("/stats")
def get_system_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get platform-wide aggregated statistics. Super admin only."""
    _require_super_admin(current_user)

    from app.models import User as UserModel, Project, Task
    from app.models.time_tracking import ActiveTimer

    total_orgs = db.query(Organization).filter(Organization.is_deleted == 0).count()
    # Organization model uses `status` (SmallInteger) — 1 = active
    active_orgs = db.query(Organization).filter(
        Organization.is_deleted == 0, Organization.status == 1
    ).count()
    inactive_orgs = total_orgs - active_orgs

    total_users = db.query(UserModel).filter(UserModel.is_deleted == 0).count()
    active_users = db.query(UserModel).filter(
        UserModel.is_deleted == 0, UserModel.status == 1
    ).count()

    total_projects = db.query(Project).filter(Project.is_deleted == 0).count()
    # Project.status is a SmallInteger (1 = active)
    active_projects = db.query(Project).filter(
        Project.is_deleted == 0, Project.status == 1
    ).count()

    total_tasks = db.query(Task).filter(Task.is_deleted == 0).count()

    active_timers = 0
    try:
        active_timers = db.query(ActiveTimer).count()
    except Exception:
        pass  # ActiveTimer table may not exist yet

    return {
        "organizations": {
            "total": total_orgs,
            "active": active_orgs,
            "inactive": inactive_orgs,
        },
        "users": {
            "total": total_users,
            "active": active_users,
        },
        "projects": {
            "total": total_projects,
            "active": active_projects,
        },
        "tasks": {
            "total": total_tasks,
        },
        "active_timers": active_timers,
    }


@router.get("/users")
def list_all_users(
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    org_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get all users across all organizations. Super admin only."""
    _require_super_admin(current_user)

    from app.models import User as UserModel
    from app.models.organization import Organization

    query = db.query(
        UserModel,
        Organization.name.label("org_name")
    ).outerjoin(Organization, UserModel.organization_id == Organization.id).filter(
        UserModel.is_deleted == 0,
    )

    if search:
        q = f"%{search}%"
        query = query.filter(
            (UserModel.name.ilike(q)) |
            (UserModel.email.ilike(q))
        )
    if org_id:
        try:
            query = query.filter(UserModel.organization_id == int(org_id))
        except (ValueError, TypeError):
            pass

    total = query.count()
    results = query.offset(skip).limit(limit).all()

    users = []
    for user, org_name in results:
        users.append({
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "status": user.status,
            "organization_id": user.organization_id,
            "organization_name": org_name,
            "avatar_url": getattr(user, "avatar_url", None),
            "position": getattr(user, "position", None),
            "last_login_at": getattr(user, "last_login_at", None),
            "created_at": user.created_at,
        })

    return {"users": users, "total": total, "skip": skip, "limit": limit}


@router.put("/users/{user_id}/status")
def update_user_status(
    user_id: str,
    data: UpdateUserStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a user's status (activate/deactivate). Super admin only."""
    _require_super_admin(current_user)

    from app.models import User as UserModel

    try:
        uid = int(user_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid user_id")

    user = db.query(UserModel).filter(UserModel.id == uid, UserModel.is_deleted == 0).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    new_status = data.user_status
    if new_status not in ("active", "inactive", "suspended"):
        raise HTTPException(status_code=400, detail="Invalid status. Use: active, inactive, suspended")

    # Map status labels to the SmallInteger `status` column
    status_map = {"active": 1, "inactive": 0, "suspended": 0}
    user.status = status_map.get(new_status, 0)

    db.commit()
    db.refresh(user)
    return {"success": True, "user_id": user.id, "status": user.status}
