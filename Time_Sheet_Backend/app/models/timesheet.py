import uuid
from enum import Enum as PyEnum

from sqlalchemy import BigInteger, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class TimesheetStatus(str, PyEnum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    DENIED = "denied"
    RETURNED = "returned"

    # Legacy compatibility values kept for older data already in the database.
    SUBMITTED = "submitted"
    REJECTED = "rejected"


class TimesheetDecision(str, PyEnum):
    PENDING = "pending"
    RESUBMITTED = "resubmitted"
    APPROVED = "approved"
    DENIED = "denied"
    AUTO_APPROVED = "auto_approved"


class Timesheet(Base):
    """Weekly timesheet container with approval workflow metadata."""

    __tablename__ = "timesheets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=True, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    week_starting = Column(Date, nullable=False, index=True)
    status = Column(String(30), default=TimesheetStatus.DRAFT.value, index=True)
    total_hours = Column(Float, default=0.0)
    achievement = Column(Text, nullable=True)
    decision_comment = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    denied_at = Column(DateTime, nullable=True)
    returned_at = Column(DateTime, nullable=True)
    last_resubmitted_at = Column(DateTime, nullable=True)
    approval_owner_project_id = Column(BigInteger, ForeignKey("projects.id"), nullable=True)
    approval_owner_user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)

    user = relationship("User", back_populates="timesheets", foreign_keys=[user_id])
    entries = relationship("TimeEntry", back_populates="timesheet", cascade="all, delete-orphan")
    approval_owner_project = relationship("Project", foreign_keys=[approval_owner_project_id])
    approval_owner_user = relationship("User", foreign_keys=[approval_owner_user_id])
    approvals = relationship(
        "TimesheetApproval",
        back_populates="timesheet",
        cascade="all, delete-orphan",
        order_by="TimesheetApproval.created_at.asc()",
    )
    row_approvals = relationship(
        "TimesheetRowApproval",
        back_populates="timesheet",
        cascade="all, delete-orphan",
        order_by="TimesheetRowApproval.created_at.asc()",
    )


class TimeEntry(Base):
    """Normalized storage for weekly time-card rows split across 7 days."""

    __tablename__ = "time_entries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timesheet_id = Column(String(36), ForeignKey("timesheets.id"), nullable=False, index=True)
    project_id = Column(BigInteger, ForeignKey("projects.id"), nullable=True)
    task_id = Column(BigInteger, ForeignKey("tasks.id"), nullable=True)
    task_name = Column(String(255), nullable=True)
    milestone_id = Column(BigInteger, ForeignKey("milestones.id"), nullable=True)
    sprint_id = Column(BigInteger, ForeignKey("sprints.id"), nullable=True)
    epic_id = Column(String(36), nullable=True)
    day = Column(Date, nullable=False)
    hours = Column(Float, default=0.0)
    notes = Column(Text, nullable=True)
    expenditure_type = Column(String(120), nullable=True)
    line_key = Column(String(64), nullable=True, index=True)
    line_order = Column(Integer, nullable=False, default=0)

    timesheet = relationship("Timesheet", back_populates="entries")
    project = relationship("Project", back_populates="time_entries")
    task = relationship("Task", back_populates="time_entries")


class TimesheetApproval(Base):
    """Immutable approval history for weekly timesheets."""

    __tablename__ = "timesheet_approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timesheet_id = Column(String(36), ForeignKey("timesheets.id"), nullable=False, index=True)
    approver_user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    actor_user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    decision = Column(String(30), nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    acted_at = Column(DateTime, nullable=True)

    timesheet = relationship("Timesheet", back_populates="approvals")
    approver = relationship("User", foreign_keys=[approver_user_id])
    actor = relationship("User", foreign_keys=[actor_user_id])


class TimesheetRowApproval(Base):
    """Immutable approval history for individual weekly timesheet rows."""

    __tablename__ = "timesheet_row_approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timesheet_id = Column(String(36), ForeignKey("timesheets.id"), nullable=False, index=True)
    line_key = Column(String(64), nullable=False, index=True)
    approver_user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    actor_user_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    decision = Column(String(30), nullable=False)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    acted_at = Column(DateTime, nullable=True)

    timesheet = relationship("Timesheet", back_populates="row_approvals")
    approver = relationship("User", foreign_keys=[approver_user_id])
    actor = relationship("User", foreign_keys=[actor_user_id])
