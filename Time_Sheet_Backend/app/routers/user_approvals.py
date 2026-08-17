"""User approval management router — for org admins to approve/reject registrations."""
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models import User
from app.routers._common import log_activity
from app.utils import get_current_active_user
from app.utils.role_guards import is_admin
from app.utils.tenant import is_super_admin, get_org_id

router = APIRouter()


# ─── Schemas ─────────────────────────────────────────────────────────────────

class UserApprovalResponse(BaseModel):
    id: str
    name: str
    email: str
    role: Optional[str] = None
    status: Optional[int] = None
    organization_id: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ApprovalAction(BaseModel):
    reason: Optional[str] = None  # Optional reason for rejection/suspension


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _user_to_response(user: User) -> UserApprovalResponse:
    """Convert a User ORM instance to the approval response, handling ORM relationships."""
    role_name = None
    if user.role:
        role_name = user.role.name if hasattr(user.role, "name") else str(user.role)
    return UserApprovalResponse(
        id=str(user.id),
        name=user.name,
        email=user.email,
        role=role_name,
        status=user.status,
        organization_id=str(user.organization_id) if user.organization_id else None,
        created_at=user.created_at,
    )


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/users/pending", response_model=List[UserApprovalResponse])
def list_pending_users(
    status_filter: Optional[int] = None,  # 0=inactive/pending, 1=active/approved
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List users pending approval in the current org. Org admins and super admins only."""
    if not is_admin(current_user) and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Admin access required")

    query = db.query(User).filter(User.is_deleted == 0)

    if is_super_admin(current_user):
        # Super admin can see all pending users across all orgs
        pass
    else:
        # Org admin sees only their org
        org_id = get_org_id(current_user)
        if not org_id:
            return []
        query = query.filter(User.organization_id == org_id)

    # Apply status filter — 0 = pending/inactive, 1 = approved/active
    filter_val = status_filter if status_filter is not None else 0
    query = query.filter(User.status == filter_val)

    users = query.order_by(User.created_at.desc()).all()
    return [_user_to_response(u) for u in users]


@router.put("/users/{user_id}/approve", response_model=UserApprovalResponse)
def approve_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Approve a pending user. Org admin or super admin only."""
    if not is_admin(current_user) and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Admin access required")

    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Ensure org admin only approves users in their org
    if not is_super_admin(current_user):
        if user.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="You can only approve users in your organization")

    user.status = 1  # active / approved
    db.commit()
    db.refresh(user)
    log_activity(db, "user_approvals", "approve", current_user, {"approved_user_id": user.id})
    return _user_to_response(user)


@router.put("/users/{user_id}/reject", response_model=UserApprovalResponse)
def reject_user(
    user_id: str,
    action: Optional[ApprovalAction] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Reject a pending user. Org admin or super admin only."""
    if not is_admin(current_user) and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Admin access required")

    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not is_super_admin(current_user):
        if user.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="You can only reject users in your organization")

    user.status = 0  # inactive / rejected
    db.commit()
    db.refresh(user)
    log_activity(db, "user_approvals", "reject", current_user, {"rejected_user_id": user.id})
    return _user_to_response(user)


@router.put("/users/{user_id}/suspend", response_model=UserApprovalResponse)
def suspend_user(
    user_id: str,
    action: Optional[ApprovalAction] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Suspend an active user. Org admin or super admin only."""
    if not is_admin(current_user) and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Admin access required")

    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not is_super_admin(current_user):
        if user.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="You can only suspend users in your organization")

    # Cannot suspend yourself
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot suspend your own account")

    user.status = 0  # suspended = inactive
    db.commit()
    db.refresh(user)
    log_activity(db, "user_approvals", "suspend", current_user, {"suspended_user_id": user.id})
    return _user_to_response(user)


@router.put("/users/{user_id}/reactivate", response_model=UserApprovalResponse)
def reactivate_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Re-activate a suspended or rejected user."""
    if not is_admin(current_user) and not is_super_admin(current_user):
        raise HTTPException(status_code=403, detail="Admin access required")

    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not is_super_admin(current_user):
        if user.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="Access denied")

    user.status = 1  # reactivated = active
    db.commit()
    db.refresh(user)
    log_activity(db, "user_approvals", "reactivate", current_user, {"reactivated_user_id": user.id})
    return _user_to_response(user)
