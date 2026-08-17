import uuid
from datetime import datetime
from sqlalchemy import BigInteger, Column, String, Date, Text, ForeignKey, Numeric, DateTime, Integer, Boolean, func
from sqlalchemy.orm import relationship
from app.database import Base


class LeaveType(Base):
    __tablename__ = "leave_types"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    code = Column(String(20), nullable=False)
    is_paid = Column(Boolean, default=True)
    accrual_frequency = Column(String(20), nullable=True)  # monthly | yearly | none
    accrual_amount = Column(Numeric(5, 2), nullable=True)
    max_balance = Column(Numeric(5, 2), nullable=True)
    carry_forward_limit = Column(Numeric(5, 2), nullable=True)
    requires_document = Column(Boolean, default=False)
    color = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    policies = relationship("LeavePolicy", back_populates="leave_type", cascade="all, delete-orphan")
    balances = relationship("LeaveBalance", back_populates="leave_type")
    requests = relationship("LeaveRequest", back_populates="leave_type")


class LeavePolicy(Base):
    __tablename__ = "leave_policies"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    leave_type_id = Column(String(36), ForeignKey("leave_types.id"), nullable=False)
    department_id = Column(BigInteger, ForeignKey("departments.id"), nullable=True)
    employment_type = Column(String(50), nullable=True)
    annual_entitlement = Column(Numeric(5, 2), nullable=True)
    min_notice_days = Column(Integer, default=0)
    max_consecutive_days = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    leave_type = relationship("LeaveType", back_populates="policies")
    department = relationship("Department")


class LeaveBalance(Base):
    __tablename__ = "leave_balances"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    leave_type_id = Column(String(36), ForeignKey("leave_types.id"), nullable=False)
    period_year = Column(Integer, nullable=False)
    opening_balance = Column(Numeric(6, 2), default=0)
    accrued = Column(Numeric(6, 2), default=0)
    used = Column(Numeric(6, 2), default=0)
    adjusted = Column(Numeric(6, 2), default=0)
    closing_balance = Column(Numeric(6, 2), default=0)

    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User")
    leave_type = relationship("LeaveType", back_populates="balances")


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    leave_type_id = Column(String(36), ForeignKey("leave_types.id"), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    is_half_day = Column(Boolean, default=False)
    total_days = Column(Numeric(4, 1), nullable=False)
    reason = Column(Text, nullable=True)
    status = Column(String(20), default="draft")  # draft | pending | approved | rejected | cancelled
    current_approval_level = Column(Integer, default=0)
    required_approval_levels = Column(Integer, default=1)
    
    submitted_at = Column(DateTime, nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User")
    leave_type = relationship("LeaveType", back_populates="requests")
    approvals = relationship("LeaveApproval", back_populates="leave_request", cascade="all, delete-orphan")


class LeaveApproval(Base):
    __tablename__ = "leave_approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    leave_request_id = Column(String(36), ForeignKey("leave_requests.id"), nullable=False)
    approver_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    level = Column(Integer, nullable=True)
    status = Column(String(20), nullable=True)  # pending | approved | rejected
    decision_at = Column(DateTime, nullable=True)
    comments = Column(Text, nullable=True)

    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    leave_request = relationship("LeaveRequest", back_populates="approvals")
    approver = relationship("User")
