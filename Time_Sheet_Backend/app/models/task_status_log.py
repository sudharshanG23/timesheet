"""Task Status Log model — tracks status transitions."""
from sqlalchemy import Column, DateTime, ForeignKey, SmallInteger
from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE


class TaskStatusLog(Base):
    """Logs every status change on a task."""
    __tablename__ = "task_status_logs"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=True)
    from_status_id = Column(ID_COLUMN_TYPE, ForeignKey("task_statuses.id"), nullable=True)
    to_status_id = Column(ID_COLUMN_TYPE, ForeignKey("task_statuses.id"), nullable=True)
    changed_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    changed_at = Column(DateTime, nullable=True)

    status = Column(SmallInteger, default=1)
    is_deleted = Column(SmallInteger, default=0)
    created_at = Column(DateTime, nullable=True, default=None)
    updated_at = Column(DateTime, nullable=True, default=None)
    deleted_at = Column(DateTime, nullable=True, default=None)
