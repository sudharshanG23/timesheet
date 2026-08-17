"""Task assignment workflow logs."""
from sqlalchemy import Column, DateTime, ForeignKey, SmallInteger, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE


class TaskAssignmentLog(Base):
    """Audit log for assignment accept/reject/delegate actions."""

    __tablename__ = "task_assignment_logs"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=True)
    task_id = Column(ID_COLUMN_TYPE, ForeignKey("tasks.id"), nullable=True)
    from_user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    to_user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    action = Column(SmallInteger, nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=True, default=None)

    task = relationship("Task", backref="assignment_logs")
    organization = relationship("Organization")
    from_user = relationship("User", foreign_keys=[from_user_id])
    to_user = relationship("User", foreign_keys=[to_user_id])
