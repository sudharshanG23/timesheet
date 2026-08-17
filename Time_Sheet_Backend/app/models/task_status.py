"""Task Status board model (management CRUD)."""
from sqlalchemy import Column, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class TaskStatusBoard(TimesheetBase, Base):
    """Org-configurable board columns for tasks (To Do, In Progress, Done…).

    Named TaskStatusBoard to avoid collision with the TaskStatus string enum
    that already lives in models/__init__.py.
    """
    __tablename__ = "task_statuses"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(100), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    sequence = Column(Integer, nullable=True)
    color = Column(String(20), nullable=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_task_statuses_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
