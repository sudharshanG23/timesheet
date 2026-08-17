"""Task model."""
from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, Numeric, SmallInteger, String, Text, text
from sqlalchemy.orm import relationship, synonym

from app.database import Base
from app.constants import ASSIGNMENT_PENDING
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Task(TimesheetBase, Base):
    __tablename__ = "tasks"

    # status (SmallInteger, 1=Active, 0=Inactive) inherited from TimesheetBase.
    # status_id FK references task_statuses for workflow/kanban board columns.

    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    milestone_id = Column(ID_COLUMN_TYPE, ForeignKey("milestones.id"), nullable=True)
    sprint_id = Column(ID_COLUMN_TYPE, ForeignKey("sprints.id"), nullable=True)
    epic_id = Column(String(36), nullable=True)  # epics.id is UUID, no FK constraint
    parent_task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=True)

    status_id = Column(ID_COLUMN_TYPE, ForeignKey("task_statuses.id"), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    assigned_to = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    assignment_status = Column(SmallInteger, nullable=True, default=ASSIGNMENT_PENDING, server_default=text("0"))
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    reporting_to = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    estimated_hours = Column(Numeric(10, 2), nullable=True)
    priority = Column(SmallInteger, nullable=True)
    start_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)
    # Canonical column is now ``allow_delegate`` (correctly spelled). The
    # legacy ``allow_deligate`` DB column is still maintained by
    # schema_repairs for back-compat and one-way data sync at startup, but
    # all ORM reads/writes flow through the new column. A SQLAlchemy
    # ``synonym`` keeps the old Python attribute working during the
    # deprecation window so existing call sites do not break.
    allow_delegate = Column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    allow_deligate = synonym("allow_delegate")
    completed_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="tasks")
    milestone = relationship("Milestone", back_populates="tasks")
    assignee = relationship("User", foreign_keys=[assigned_to])
    creator = relationship("User", foreign_keys=[created_by])
    reporter = relationship("User", foreign_keys=[reporting_to])
    parent_task = relationship("Task", remote_side="Task.id", backref="subtasks", foreign_keys=[parent_task_id])
    sprint = relationship("Sprint")
    # epic relationship omitted: no FK constraint because epics are owned by project_structure.
    task_status_ref = relationship("TaskStatusBoard")
    timesheet_entries = relationship("TimesheetEntry", back_populates="task")
    time_entries = relationship("TimeEntry", back_populates="task")
    task_time_logs = relationship("TaskTimeLog", backref="task")
    task_assignees = relationship("TaskAssignee", back_populates="task")
    comments = relationship("TaskComment", back_populates="task")
    attachments = relationship("TaskAttachment", back_populates="task")
    audit_logs = relationship("TaskAuditLog", back_populates="task")

    __table_args__ = (
        Index("ix_tasks_assigned_to", "assigned_to"),
        Index("ix_tasks_due_date", "due_date"),
        Index("ix_tasks_project_id_is_deleted", "project_id", "is_deleted"),
        Index("ix_tasks_status_id", "status_id"),
    )
