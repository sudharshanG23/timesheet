"""Email Logs API router."""
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel

from app.database import get_db
from app.models import User, EmailLog
from app.utils import get_current_active_user

router = APIRouter()

# =============== Schemas ===============

class EmailLogResponse(BaseModel):
    id: str
    organization_id: Optional[int] = None
    to: str
    recipient_name: Optional[str] = None
    subject: str
    template_id: Optional[str] = None
    status: str
    sendtime: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    error_message: Optional[str] = None
    content: str
    
    class Config:
        from_attributes = True

class EmailLogListResponse(BaseModel):
    id: str
    organization_id: Optional[int] = None
    to: str
    recipient_name: Optional[str] = None
    subject: str
    template_id: Optional[str] = None
    status: str
    sendtime: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True

class EmailLogsPaginated(BaseModel):
    logs: List[EmailLogListResponse]
    total: int
    skip: int
    limit: int

# =============== Endpoints ===============

@router.get("/logs", response_model=EmailLogsPaginated)
def get_email_logs(
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    sort_by: Optional[str] = Query("sent_at"),
    sort_order: Optional[str] = Query("desc"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get email logs. Admins see all logs, regular users see only their own."""
    query = db.query(EmailLog)
    
    # RBAC: Non-admins only see their own logs
    if getattr(current_user, "is_admin", 0) != 1:
        query = query.filter(EmailLog.user_id == current_user.id)
    
    # Server-side search (covers email/to, subject, and name)
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            (EmailLog.recipient_email.ilike(search_filter)) |
            (EmailLog.subject.ilike(search_filter)) |
            (EmailLog.recipient_name.ilike(search_filter))
        )
    
    total = query.count()
    
    # Dynamic Sorting
    # Default to sent_at desc
    sort_col = EmailLog.sent_at
    if sort_by == "created_at":
        sort_col = EmailLog.created_at
    elif sort_by == "to" or sort_by == "email":
        sort_col = EmailLog.recipient_email
    elif sort_by == "subject":
        sort_col = EmailLog.subject
    elif sort_by == "id":
        sort_col = EmailLog.id

    if sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())
    logs = query.offset(skip).limit(limit).all()
        
    logs_mapped = [
        EmailLogListResponse(
            id=str(log.id),
            to=log.recipient_email,
            recipient_name=log.recipient_name,
            subject=log.subject,
            template_id=log.template_id,
            status=log.status,
            sendtime=log.sendtime,
            sent_at=log.sent_at,
            created_at=log.created_at,
            error_message=log.error_message
        )
        for log in logs
    ]
    
    return {
        "logs": logs_mapped,
        "total": total,
        "skip": skip,
        "limit": limit
    }

@router.get("/logs/{log_id}", response_model=EmailLogResponse)
def get_email_log_detail(
    log_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get detailed email log including content."""
    log = db.query(EmailLog).filter(EmailLog.id == log_id).first()
    
    if not log:
        raise HTTPException(status_code=404, detail="Email log not found")
    
    # RBAC check: Non-admins can only see their own logs
    if getattr(current_user, "is_admin", 0) != 1 and log.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this log")
    
    return EmailLogResponse(
        id=str(log.id),
        to=log.recipient_email,
        recipient_name=log.recipient_name,
        subject=log.subject,
        template_id=log.template_id,
        status=log.status,
        sendtime=log.sendtime,
        sent_at=log.sent_at,
        created_at=log.created_at,
        error_message=log.error_message,
        content=log.metadata_json or ""
    )

@router.delete("/logs/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_email_log(
    log_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete an email log entry."""
    log = db.query(EmailLog).filter(EmailLog.id == log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Email log not found")

    if getattr(current_user, "is_admin", 0) != 1 and log.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this log")

    db.delete(log)
    db.commit()
