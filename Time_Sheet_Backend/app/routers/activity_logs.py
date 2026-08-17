"""Activity Logs API router — fetches data from the activity_logs table."""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc
from pydantic import BaseModel

from app.database import get_db
from app.models import User, ActivityLog
from app.utils import get_current_active_user
from app.utils.role_guards import is_organization_admin

router = APIRouter()


# =============== Schemas ===============

class ActivityLogResponse(BaseModel):
    id: str
    organization_id: Optional[int] = None
    module: str
    action: str
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    time: Optional[datetime] = None
    meta_value: Optional[dict] = None

    class Config:
        from_attributes = True


class ActivityLogsPaginated(BaseModel):
    logs: List[ActivityLogResponse]
    total: int
    skip: int
    limit: int


# =============== Endpoints ===============

@router.get("/logs", response_model=ActivityLogsPaginated)
def get_activity_logs(
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    module: Optional[str] = None,
    action: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sort_by: Optional[str] = Query("time"),
    sort_order: Optional[str] = Query("desc"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get activity logs. Admins see all logs, regular users see only their own."""
    query = (
        db.query(ActivityLog)
        .options(joinedload(ActivityLog.user))
    )

    # RBAC: Non-admins only see their own activity
    if not is_organization_admin(current_user):
        query = query.filter(ActivityLog.user_id == current_user.id)
    else:
        # Admins scope to their organization
        query = query.filter(ActivityLog.organization_id == current_user.organization_id)

    # Filters
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            (ActivityLog.module.ilike(search_filter)) |
            (ActivityLog.action.ilike(search_filter))
        )

    if module:
        query = query.filter(ActivityLog.module == module)

    if action:
        query = query.filter(ActivityLog.action == action)

    if start_date:
        try:
            start_dt = datetime.fromisoformat(start_date)
            query = query.filter(ActivityLog.time >= start_dt)
        except ValueError:
            pass

    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date)
            query = query.filter(ActivityLog.time <= end_dt)
        except ValueError:
            pass

    total = query.count()

    # Dynamic sorting
    sort_col = ActivityLog.time
    if sort_by == "module":
        sort_col = ActivityLog.module
    elif sort_by == "action":
        sort_col = ActivityLog.action
    elif sort_by == "id":
        sort_col = ActivityLog.id

    if sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    logs = query.offset(skip).limit(limit).all()

    logs_mapped = [
        ActivityLogResponse(
            id=str(log.id),
            organization_id=log.organization_id,
            module=log.module,
            action=log.action,
            user_id=log.user_id,
            user_name=log.user.name if log.user else None,
            time=log.time,
            meta_value=log.meta_value,
        )
        for log in logs
    ]

    return {
        "logs": logs_mapped,
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get("/logs/{log_id}", response_model=ActivityLogResponse)
def get_activity_log_detail(
    log_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get a single activity log entry."""
    log = (
        db.query(ActivityLog)
        .options(joinedload(ActivityLog.user))
        .filter(ActivityLog.id == log_id)
        .first()
    )

    if not log:
        raise HTTPException(status_code=404, detail="Activity log not found")

    # RBAC check
    if is_organization_admin(current_user):
        if log.organization_id != current_user.organization_id:
            raise HTTPException(status_code=403, detail="Not authorized to view this log")
    elif log.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this log")

    return ActivityLogResponse(
        id=str(log.id),
        organization_id=log.organization_id,
        module=log.module,
        action=log.action,
        user_id=log.user_id,
        user_name=log.user.name if log.user else None,
        time=log.time,
        meta_value=log.meta_value,
    )


@router.get("/modules/list", response_model=List[str])
def get_activity_modules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get distinct module names for filter dropdown."""
    query = db.query(ActivityLog.module).distinct()

    if not is_organization_admin(current_user):
        query = query.filter(ActivityLog.user_id == current_user.id)
    else:
        query = query.filter(ActivityLog.organization_id == current_user.organization_id)

    results = query.all()
    db_modules = [r[0] for r in results if r[0]]
    all_modules = list(set([
        "Organization", "Role", "DepartmentCategory", "Department", "User", 
        "ProjectUser", "ProjectInvite", "HelpCategory", "HelpArticle", "Client", 
        "ProjectType", "Project", "Milestone", "Task", "TaskComment", 
        "TaskAttachment", "TaskStatusBoard", "OrgSetting", "TimesheetEntry", 
        "Sprint", "Epic", "Team", "Workspace", "UserApproval", "View",
        "My Timesheet", "Timesheet Approvals", "Reports"
    ] + db_modules))
    return sorted(all_modules)


@router.get("/actions/list", response_model=List[str])
def get_activity_actions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get distinct action names for filter dropdown."""
    query = db.query(ActivityLog.action).distinct()

    if not is_organization_admin(current_user):
        query = query.filter(ActivityLog.user_id == current_user.id)
    else:
        query = query.filter(ActivityLog.organization_id == current_user.organization_id)

    results = query.all()
    db_actions = [r[0] for r in results if r[0]]
    all_actions = list(set([
        "created", "updated", "deleted", "logged_in", "logged_out", 
        "assigned", "completed", "approved", "rejected", "submitted", 
        "started", "stopped", "add_member", "remove_member", "reactivate_member",
        "duplicate", "share", "resequence", "view", "export"
    ] + db_actions))
    return sorted(all_actions)
