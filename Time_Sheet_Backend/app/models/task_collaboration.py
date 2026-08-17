"""Task collaboration models - Comments, Attachments, Assignees, and Audit Log."""
import uuid
from datetime import datetime
from sqlalchemy import BigInteger, Column, String, Text, Boolean, DateTime, ForeignKey, Integer, SmallInteger, JSON
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE


class TaskAssignee(Base):
    """Support for multiple assignees per task with different roles."""
    __tablename__ = "task_assignees"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(BigInteger, ForeignKey("tasks.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    role = Column(String(50), default="assignee")  # assignee, reviewer, watcher
    assigned_by_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    assigned_at = Column(DateTime, default=datetime.utcnow)
    is_primary = Column(Boolean, default=False)

    # Relationships
    task = relationship("Task", back_populates="task_assignees")
    user = relationship("User", foreign_keys=[user_id], backref="task_assignments")
    assigned_by = relationship("User", foreign_keys=[assigned_by_id])


class TaskComment(Base):
    """Comments on tasks with optional threading."""
    __tablename__ = "task_comments"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=False)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False)
    comment = Column(Text, nullable=False)
    parent_id = Column(ID_COLUMN_TYPE, ForeignKey("task_comments.id"), nullable=True)

    status = Column(SmallInteger, default=1)
    is_deleted = Column(SmallInteger, default=0)
    created_at = Column(DateTime, nullable=True, default=None)
    updated_at = Column(DateTime, nullable=True, default=None)
    deleted_at = Column(DateTime, nullable=True, default=None)

    # Relationships
    task = relationship("Task", back_populates="comments")
    user = relationship("User", backref="task_comments")
    parent_comment = relationship("TaskComment", remote_side=[id], backref="replies")
    reactions = relationship("CommentReaction", back_populates="comment", cascade="all, delete-orphan")


class TaskAttachment(Base):
    """File attachments for tasks."""
    __tablename__ = "task_attachments"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=False)
    uploaded_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False)
    file_name = Column(String(255), nullable=True)
    file_path = Column(Text, nullable=True)
    file_type = Column(String(100), nullable=True)
    file_size = Column(BigInteger, nullable=True)

    status = Column(SmallInteger, default=1)
    is_deleted = Column(SmallInteger, default=0)
    created_at = Column(DateTime, nullable=True, default=None)
    updated_at = Column(DateTime, nullable=True, default=None)
    deleted_at = Column(DateTime, nullable=True, default=None)

    # Relationships
    task = relationship("Task", back_populates="attachments")
    uploader = relationship("User", foreign_keys=[uploaded_by], backref="task_attachments")


class TaskAuditLog(Base):
    """Audit trail for task changes."""
    __tablename__ = "task_audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(BigInteger, ForeignKey("tasks.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    action = Column(String(50), nullable=False)
    field_name = Column(String(100), nullable=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    extra_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    task = relationship("Task", back_populates="audit_logs")
    user = relationship("User", backref="task_audit_entries")
