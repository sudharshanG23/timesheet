import uuid
from datetime import datetime
from sqlalchemy import BigInteger, Column, String, Date, Time, Text, ForeignKey, Numeric, DateTime, Integer, JSON, Boolean, func, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class AttendanceShift(Base):
    __tablename__ = "attendance_shifts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    code = Column(String(20), nullable=True)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    break_minutes = Column(Integer, default=0)
    grace_minutes = Column(Integer, default=0)
    working_days = Column(JSON, nullable=True)  # e.g. [1,2,3,4,5]
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    assignments = relationship("EmployeeShiftAssignment", back_populates="shift", cascade="all, delete-orphan")
    records = relationship("AttendanceRecord", back_populates="shift")


class EmployeeShiftAssignment(Base):
    __tablename__ = "employee_shift_assignments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    shift_id = Column(String(36), ForeignKey("attendance_shifts.id"), nullable=False)
    effective_from = Column(Date, nullable=False)
    effective_to = Column(Date, nullable=True)
    is_active = Column(Boolean, default=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User")
    shift = relationship("AttendanceShift", back_populates="assignments")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint('user_id', 'date', name='uq_attendance_record_user_date'),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    shift_id = Column(String(36), ForeignKey("attendance_shifts.id"), nullable=True)
    date = Column(Date, nullable=False)
    check_in_at = Column(DateTime, nullable=True)
    check_out_at = Column(DateTime, nullable=True)
    source = Column(String(30), nullable=True)  # manual | mobile | biometric | web | integration
    status = Column(String(20), nullable=True)  # present | absent | half_day | late | on_leave | holiday | weekend
    working_hours = Column(Numeric(5, 2), nullable=True)
    late_minutes = Column(Integer, default=0)
    early_leave_minutes = Column(Integer, default=0)
    is_regularized = Column(Boolean, default=False)
    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User")
    shift = relationship("AttendanceShift", back_populates="records")
    regularization_requests = relationship("AttendanceRegularizationRequest", back_populates="attendance_record", cascade="all, delete-orphan")


class AttendanceRegularizationRequest(Base):
    __tablename__ = "attendance_regularization_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(BigInteger, nullable=False, index=True)
    attendance_record_id = Column(String(36), ForeignKey("attendance_records.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    requested_check_in = Column(DateTime, nullable=True)
    requested_check_out = Column(DateTime, nullable=True)
    reason = Column(Text, nullable=False)
    status = Column(String(20), default="pending")  # pending | approved | rejected
    decided_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    decider = relationship("User", foreign_keys=[decided_by])
    attendance_record = relationship("AttendanceRecord", back_populates="regularization_requests")
