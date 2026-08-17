"""Notifications API router."""
from typing import Any, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_
from pydantic import BaseModel
from app.database import get_db
from app.models import User, Notification, NotificationPreference
from app.utils import get_current_active_user

router = APIRouter()

# Schemas
class NotificationResponse(BaseModel):
    id: str
    type: str
    title: str
    message: Optional[str] = None
    link: Optional[str] = None
    data: Optional[dict[str, Any]] = None
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime
    class Config:
        from_attributes = True

class NotificationPreferenceResponse(BaseModel):
    email_enabled: bool
    push_enabled: bool
    task_assigned: bool
    task_completed: bool
    task_due_soon: bool = False
    task_overdue: bool = False
    task_commented: bool = False
    task_mentioned: bool = False
    project_updates: bool = False
    team_updates: bool = False
    daily_digest: bool
    weekly_digest: bool
    digest_time: Optional[str] = None
    class Config:
        from_attributes = True

class NotificationPreferenceUpdate(BaseModel):
    email_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
    task_assigned: Optional[bool] = None
    task_completed: Optional[bool] = None
    task_due_soon: Optional[bool] = None
    task_overdue: Optional[bool] = None
    task_commented: Optional[bool] = None
    task_mentioned: Optional[bool] = None
    project_updates: Optional[bool] = None
    team_updates: Optional[bool] = None
    daily_digest: Optional[bool] = None
    weekly_digest: Optional[bool] = None
    digest_time: Optional[str] = None

# Endpoints
@router.get("")
def get_notifications(
    page: int = 1, page_size: int = 50, unread_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    query = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
        Notification.deleted_at.is_(None),
    )
    if unread_only:
        query = query.filter(Notification.is_read == False)
    total = query.count()
    unread = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
        Notification.deleted_at.is_(None),
    ).count()
    skip = (page - 1) * page_size
    items = query.order_by(desc(Notification.created_at)).offset(skip).limit(page_size).all()
    return {"items": items, "total": total, "unread_count": unread, "page": page, "page_size": page_size}

@router.get("/unread-count")
def get_unread_count(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
        Notification.deleted_at.is_(None),
    ).count()
    return {"unread_count": count}

@router.put("/{notification_id}/read")
def mark_as_read(notification_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id,
        or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
        Notification.deleted_at.is_(None),
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    notif.read_at = datetime.utcnow()
    notif.updated_at = datetime.utcnow()
    db.commit()
    return {"message": "Marked as read"}

@router.put("/mark-all-read")
def mark_all_read(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    now = datetime.utcnow()
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        or_(Notification.is_archived == False, Notification.is_archived.is_(None)),
        Notification.deleted_at.is_(None),
    ).update({"is_read": True, "read_at": now, "updated_at": now})
    db.commit()
    return {"message": "All marked as read"}

@router.get("/preferences", response_model=NotificationPreferenceResponse)
def get_preferences(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs

@router.put("/preferences", response_model=NotificationPreferenceResponse)
def update_preferences(data: NotificationPreferenceUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(prefs, field, value)
    db.commit()
    db.refresh(prefs)
    return prefs


# Schema for creating notifications
class NotificationCreate(BaseModel):
    type: str = "system"
    title: str
    message: Optional[str] = None
    link: Optional[str] = None


@router.post("", response_model=NotificationResponse)
def create_notification(
    data: NotificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new notification for the current user."""
    notification = Notification(
        user_id=current_user.id,
        type=data.type,
        title=data.title,
        message=data.message,
        link=data.link,
        is_read=False
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


@router.post("/sample")
def create_sample_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create sample notifications for testing."""
    sample_notifications = [
        {
            "type": "task_assigned",
            "title": "Task Assigned",
            "message": "You have been assigned to 'Implement login page'",
            "link": "/tasks"
        },
        {
            "type": "mention",
            "title": "You were mentioned",
            "message": "@you Can you review this PR when you get a chance?",
            "link": "/tasks"
        },
        {
            "type": "comment",
            "title": "New Comment",
            "message": "Great progress! Let's discuss the next steps in our standup.",
            "link": "/tasks"
        },
        {
            "type": "reminder",
            "title": "Task Due Soon",
            "message": "'Dashboard UI Design' is due in 2 hours",
            "link": "/tasks"
        },
        {
            "type": "approval",
            "title": "Approval Request",
            "message": "Time off request needs your approval",
            "link": "/my-expense/approvals"
        },
        {
            "type": "system",
            "title": "System Update",
            "message": "New features have been added to the dashboard",
            "link": "/dashboard"
        }
    ]
    
    created = []
    for notif_data in sample_notifications:
        notification = Notification(
            user_id=current_user.id,
            type=notif_data["type"],
            title=notif_data["title"],
            message=notif_data["message"],
            link=notif_data["link"],
            is_read=False
        )
        db.add(notification)
        created.append(notification)
    
    db.commit()
    return {"message": f"Created {len(created)} sample notifications", "count": len(created)}


@router.delete("/{notification_id}", status_code=204)
def delete_notification(
    notification_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete/archive a notification for the current user."""
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id,
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    now = datetime.utcnow()
    notif.is_archived = True
    notif.deleted_at = now
    notif.updated_at = now
    db.commit()
    return None


# ─── Notification Rules (Reminders & Escalations) ────────────────────────────

class NotificationRuleCreate(BaseModel):
    rule_type: str  # "reminder" or "escalation"
    name: str
    trigger_event: str  # "due_soon", "overdue", "status_changed"
    trigger_offset_hours: Optional[int] = None  # e.g. 24 = 24h before due
    action_type: str  # "notify_assignee", "notify_lead", "notify_pm"
    escalation_after_hours: Optional[int] = None
    is_active: bool = True


@router.get("/rules")
def list_notification_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Notification rules are not user-scoped in the current database schema."""
    return []


@router.post("/rules", status_code=201)
def create_notification_rule(
    data: NotificationRuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Reject rule creation until the current schema can represent rule ownership safely."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Notification rules are not supported by the current database schema.",
    )


@router.delete("/rules/{rule_id}", status_code=204)
def delete_notification_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Reject rule deletion until the current schema can represent rule ownership safely."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Notification rules are not supported by the current database schema.",
    )

