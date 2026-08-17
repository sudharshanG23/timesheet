"""Milestone model."""
from sqlalchemy import Column, Date, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Milestone(TimesheetBase, Base):
    __tablename__ = "milestones"

    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    name = Column(String(255), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    description = Column(Text, nullable=True)
    start_date = Column(Date, nullable=True)
    due_date = Column(Date, nullable=True)
    budget_hours = Column(Numeric(10, 2), nullable=True)

    __table_args__ = (
        Index(
            "uq_milestones_project_slug_active",
            "project_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    project = relationship("Project", back_populates="milestones")
    tasks = relationship("Task", back_populates="milestone")
