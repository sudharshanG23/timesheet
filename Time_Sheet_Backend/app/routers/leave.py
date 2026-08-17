from typing import List, Optional
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.user import User
from app.models.leave import LeaveType, LeaveBalance, LeaveRequest, LeaveApproval
from app.models.project_user import ProjectUser
from app.models.notification import Notification
from app.utils import get_current_active_user

router = APIRouter()

# --- Pydantic Schemas ---

class LeaveTypeResponse(BaseModel):
    id: str
    name: str
    code: str
    is_paid: bool
    is_active: bool

    class Config:
        from_attributes = True

class LeaveBalanceResponse(BaseModel):
    id: str
    leave_type_id: str
    period_year: int
    accrued: float
    used: float
    closing_balance: float
    leave_type: LeaveTypeResponse

    class Config:
        from_attributes = True

class LeaveRequestCreate(BaseModel):
    leave_type_id: str
    start_date: date
    end_date: date
    reason: Optional[str] = None

class LeaveUserResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str

    class Config:
        from_attributes = True

class LeaveRequestResponse(BaseModel):
    id: str
    leave_type_id: str
    start_date: date
    end_date: date
    total_days: float
    reason: Optional[str]
    status: str
    created_at: datetime
    leave_type: LeaveTypeResponse
    user_id: int
    user: Optional[LeaveUserResponse] = None

    class Config:
        from_attributes = True


# --- Helper Functions ---

def get_user_manager(db: Session, user_id: int, org_id: int) -> Optional[int]:
    """Find the manager for a given user."""
    pu = db.query(ProjectUser).filter(
        ProjectUser.user_id == user_id,
        ProjectUser.organization_id == org_id,
        ProjectUser.reporting_to.isnot(None),
        ProjectUser.is_deleted == 0
    ).first()
    if pu:
        return pu.reporting_to
        
    # Fallback to an admin
    admin = db.query(User).filter(
        User.organization_id == org_id,
        User.is_admin == 1,
        User.is_deleted == 0,
        User.id != user_id
    ).first()
    if admin:
        return admin.id
    return None

def create_notification(db: Session, user_id: int, org_id: int, title: str, message: str, link: str = "/leave"):
    notif = Notification(
        organization_id=org_id,
        user_id=user_id,
        type="leave_update",
        title=title,
        message=message,
        link=link
    )
    db.add(notif)


# --- Endpoints ---

@router.get("/types", response_model=List[LeaveTypeResponse])
def get_leave_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    types = db.query(LeaveType).filter(
        LeaveType.organization_id == current_user.organization_id,
        LeaveType.is_active == True
    ).all()
    return types


@router.get("/balances", response_model=List[LeaveBalanceResponse])
def get_leave_balances(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    year = datetime.utcnow().year
    balances = db.query(LeaveBalance).filter(
        LeaveBalance.user_id == current_user.id,
        LeaveBalance.period_year == year
    ).all()
    
    if not balances:
        # Seed balances if missing
        types = db.query(LeaveType).filter(LeaveType.organization_id == current_user.organization_id).all()
        for t in types:
            bal = LeaveBalance(
                organization_id=current_user.organization_id,
                user_id=current_user.id,
                leave_type_id=t.id,
                period_year=year,
                accrued=10 if t.code == 'CL' else 5,
                closing_balance=10 if t.code == 'CL' else 5
            )
            db.add(bal)
            balances.append(bal)
        db.commit()

    return balances


@router.get("/requests", response_model=List[LeaveRequestResponse])
def get_leave_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    requests = db.query(LeaveRequest).filter(
        LeaveRequest.organization_id == current_user.organization_id,
        LeaveRequest.status != 'draft'
    ).filter(
        (LeaveRequest.user_id == current_user.id) | 
        (LeaveRequest.id.in_(
            db.query(LeaveApproval.leave_request_id).filter(
                LeaveApproval.approver_id == current_user.id
            )
        ))
    ).order_by(LeaveRequest.created_at.desc()).all()
    
    return requests


@router.post("/requests", response_model=LeaveRequestResponse)
def create_leave_request(
    data: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    total_days = (data.end_date - data.start_date).days + 1
    if total_days <= 0:
        raise HTTPException(status_code=400, detail="End date must be after start date")
        
    year = data.start_date.year
    balance = db.query(LeaveBalance).filter(
        LeaveBalance.user_id == current_user.id,
        LeaveBalance.leave_type_id == data.leave_type_id,
        LeaveBalance.period_year == year
    ).first()
    
    if not balance or balance.closing_balance < total_days:
        raise HTTPException(status_code=400, detail="Insufficient leave balance")
        
    # Deduct balance
    balance.used = float(balance.used) + total_days
    balance.closing_balance = float(balance.accrued) - balance.used
    
    req = LeaveRequest(
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        leave_type_id=data.leave_type_id,
        start_date=data.start_date,
        end_date=data.end_date,
        total_days=total_days,
        reason=data.reason,
        status="pending",
        submitted_at=datetime.utcnow()
    )
    db.add(req)
    db.flush()
    
    # Create Approval workflow
    manager_id = get_user_manager(db, current_user.id, current_user.organization_id)
    if manager_id:
        approval = LeaveApproval(
            leave_request_id=req.id,
            approver_id=manager_id,
            level=1,
            status="pending"
        )
        db.add(approval)
        
        # Notify manager
        create_notification(
            db, manager_id, current_user.organization_id,
            "New Leave Request",
            f"{current_user.first_name} applied for leave from {data.start_date} to {data.end_date}."
        )
        
    db.commit()
    db.refresh(req)
    return req


@router.put("/requests/{leave_id}/approve", response_model=LeaveRequestResponse)
def approve_leave_request(
    leave_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    req = db.query(LeaveRequest).filter(
        LeaveRequest.id == leave_id,
        LeaveRequest.organization_id == current_user.organization_id
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="Leave request not found")
        
    req.status = "approved"
    req.decided_at = datetime.utcnow()
    
    approval = db.query(LeaveApproval).filter(
        LeaveApproval.leave_request_id == leave_id,
        LeaveApproval.approver_id == current_user.id
    ).first()
    if approval:
        approval.status = "approved"
        approval.decision_at = datetime.utcnow()
        
    # Notify employee
    create_notification(
        db, req.user_id, current_user.organization_id,
        "Leave Approved",
        f"Your leave from {req.start_date} to {req.end_date} was approved."
    )
        
    db.commit()
    db.refresh(req)
    return req


@router.put("/requests/{leave_id}/reject", response_model=LeaveRequestResponse)
def reject_leave_request(
    leave_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    req = db.query(LeaveRequest).filter(
        LeaveRequest.id == leave_id,
        LeaveRequest.organization_id == current_user.organization_id
    ).first()
    if not req:
        raise HTTPException(status_code=404, detail="Leave request not found")
        
    if req.status == "rejected":
        return req
        
    req.status = "rejected"
    req.decided_at = datetime.utcnow()
    
    approval = db.query(LeaveApproval).filter(
        LeaveApproval.leave_request_id == leave_id,
        LeaveApproval.approver_id == current_user.id
    ).first()
    if approval:
        approval.status = "rejected"
        approval.decision_at = datetime.utcnow()
        
    # Refund balance
    year = req.start_date.year
    balance = db.query(LeaveBalance).filter(
        LeaveBalance.user_id == req.user_id,
        LeaveBalance.leave_type_id == req.leave_type_id,
        LeaveBalance.period_year == year
    ).first()
    if balance:
        balance.used = float(balance.used) - float(req.total_days)
        balance.closing_balance = float(balance.accrued) - balance.used
        
    # Notify employee
    create_notification(
        db, req.user_id, current_user.organization_id,
        "Leave Rejected",
        f"Your leave from {req.start_date} to {req.end_date} was rejected."
    )
        
    db.commit()
    db.refresh(req)
    return req
