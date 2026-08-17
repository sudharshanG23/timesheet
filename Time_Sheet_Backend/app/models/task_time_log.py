"""Task Time Log model — tracks time spent on tasks."""
from sqlalchemy import Column, DateTime, ForeignKey, Numeric, SmallInteger, String
from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE


class TaskTimeLog(Base):
    """Time entries logged against tasks."""
    __tablename__ = "task_time_logs"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=True)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    duration = Column(Numeric(6, 2), nullable=True)  # in hours
    description = Column(String, nullable=True)

    status = Column(SmallInteger, default=1)
    is_deleted = Column(SmallInteger, default=0)
    created_at = Column(DateTime, nullable=True, default=None)
    updated_at = Column(DateTime, nullable=True, default=None)
    deleted_at = Column(DateTime, nullable=True, default=None)
