import json
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import SupportRequest, User, SupportStatus
from app.schemas import (
    PaginatedResponse,
    SupportRequestCreate, SupportRequestUpdate, SupportRequestResponse, UserBrief
)
from app.utils import get_current_active_user
from app.utils.role_guards import is_manager, is_organization_admin
from app.services.notification_service import NotificationService
from app.routers._common import log_activity

router = APIRouter()


@router.get("", response_model=PaginatedResponse[SupportRequestResponse])
def get_all_support_requests(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user_id: str = None,
    status_filter: str = None,
    priority: str = None,
    is_draft: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """List support requests with optional filters (paginated)."""
    query = db.query(SupportRequest)

    # Non-admins see only their own
    if (not is_manager(current_user)):
        query = query.filter(SupportRequest.user_id == current_user.id)
    elif user_id:
        query = query.filter(SupportRequest.user_id == user_id)

    if status_filter:
        query = query.filter(SupportRequest.status == status_filter)

    if priority:
        query = query.filter(SupportRequest.priority == priority)

    if is_draft is not None:
        query = query.filter(SupportRequest.is_draft == is_draft)

    query = query.order_by(SupportRequest.created_at.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()

    items: list[SupportRequestResponse] = []
    for req in rows:
        resp = SupportRequestResponse.model_validate(req)
        if req.user:
            resp.user = UserBrief.model_validate(req.user)
        items.append(resp)

    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/my", response_model=List[SupportRequestResponse])
def get_my_support_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's support requests."""
    results = db.query(SupportRequest).filter(
        SupportRequest.user_id == current_user.id
    ).order_by(SupportRequest.created_at.desc()).all()
    
    response_list = []
    for req in results:
        resp = SupportRequestResponse.model_validate(req)
        if req.user:
            resp.user = UserBrief.model_validate(req.user)
        response_list.append(resp)
    
    return response_list


@router.get("/users-list", response_model=List[UserBrief])
def get_support_users(
    search: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get available users for recipient selection in support requests."""
    query = db.query(User).filter(User.is_deleted == 0, User.id != current_user.id)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (User.name.ilike(search_term)) |
            (User.email.ilike(search_term))
        )
    
    users = query.order_by(User.name).limit(50).all()
    return [UserBrief.model_validate(u) for u in users]


@router.post("", response_model=SupportRequestResponse, status_code=status.HTTP_201_CREATED)
def create_support_request(
    request_data: SupportRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new support request."""
    db_request = SupportRequest(
        user_id=current_user.id,
        message=request_data.message,
        subject=request_data.subject,
        priority=request_data.priority or "normal",
        related_module=request_data.related_module,
        image_url=request_data.image_url,
        is_draft=request_data.is_draft,
        recipient_ids=json.dumps(request_data.recipient_ids) if request_data.recipient_ids else None,
    )
    
    db.add(db_request)
    log_activity(db, "support", "create", current_user, {"subject": db_request.subject})
    db.commit()
    db.refresh(db_request)
    
    # Only notify if not a draft
    if not request_data.is_draft:
        # Notify specific recipients or admins
        notify_user_ids = request_data.recipient_ids or []
        if not notify_user_ids:
            admins = db.query(User).filter(User.role == "admin").all()
            notify_user_ids = [a.id for a in admins]
        
        for uid in notify_user_ids:
            if uid != current_user.id:
                NotificationService.create_notification(
                    db=db,
                    user_id=uid,
                    notification_type="system",
                    title="New Support Request",
                    message=f"{current_user.name}: {request_data.subject or request_data.message[:50]}...",
                    link="/support"
                )
    
    # Build response
    resp = SupportRequestResponse.model_validate(db_request)
    if db_request.user:
        resp.user = UserBrief.model_validate(db_request.user)
    
    return resp


@router.get("/{request_id}", response_model=SupportRequestResponse)
def get_support_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get a specific support request by ID."""
    request = db.query(SupportRequest).filter(SupportRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=404, detail="Support request not found")
    
    # Check access
    if (not is_manager(current_user)) and request.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    resp = SupportRequestResponse.model_validate(request)
    if request.user:
        resp.user = UserBrief.model_validate(request.user)
    
    return resp


@router.put("/{request_id}", response_model=SupportRequestResponse)
def update_support_request(
    request_id: str,
    request_data: SupportRequestUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update a support request."""
    request = db.query(SupportRequest).filter(SupportRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=404, detail="Support request not found")
    
    if request_data.message is not None:
        request.message = request_data.message
    if request_data.subject is not None:
        request.subject = request_data.subject
    if request_data.priority is not None:
        request.priority = request_data.priority
    if request_data.related_module is not None:
        request.related_module = request_data.related_module
    if request_data.image_url is not None:
        request.image_url = request_data.image_url
    if request_data.is_draft is not None:
        request.is_draft = request_data.is_draft
    if request_data.recipient_ids is not None:
        request.recipient_ids = json.dumps(request_data.recipient_ids)
    if request_data.status is not None:
        if request_data.status == SupportStatus.RESOLVED.value:
            request.resolved_at = datetime.utcnow()
        request.status = request_data.status
    
    log_activity(db, "support", "update", current_user, {"support_request_id": request.id, "status": request.status})
    db.commit()
    db.refresh(request)
    
    # Notify user if status changed
    if request_data.status and request.user_id != current_user.id:
        NotificationService.create_notification(
            db=db,
            user_id=request.user_id,
            notification_type="system",
            title="Support Request Updated",
            message=f"Your support request status has been updated to {request.status}",
            link="/support"
        )
    
    resp = SupportRequestResponse.model_validate(request)
    if request.user:
        resp.user = UserBrief.model_validate(request.user)
    
    return resp


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_support_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a support request."""
    request = db.query(SupportRequest).filter(SupportRequest.id == request_id).first()
    if not request:
        raise HTTPException(status_code=404, detail="Support request not found")
    
    if request.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    
    log_activity(db, "support", "delete", current_user, {"support_request_id": request.id})
    db.delete(request)
    db.commit()
    return None
