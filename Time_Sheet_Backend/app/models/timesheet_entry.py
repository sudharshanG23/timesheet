"""Timesheet entry model."""
from sqlalchemy import Column, Date, DateTime, ForeignKey, Numeric, SmallInteger, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class TimesheetEntry(TimesheetBase, Base):
    __tablename__ = "timesheet_entries"

    status = Column(SmallInteger, nullable=True, server_default=text("0"))

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False)
    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=True)
    date = Column(Date, nullable=False)
    hours_logged = Column(Numeric(5, 2), nullable=False)
    description = Column(Text, nullable=True)
    billable = Column(SmallInteger, nullable=True, server_default=text("0"))
    approved_by = Column(ID_COLUMN_TYPE, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    rejection_reason = Column(Text, nullable=True)

    organization = relationship("Organization", back_populates="timesheet_entries")
    user = relationship("User", back_populates="timesheet_entries")
    project = relationship("Project", back_populates="timesheet_entries")
    task = relationship("Task", back_populates="timesheet_entries")
