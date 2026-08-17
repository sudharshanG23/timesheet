"""Sprint model."""
from sqlalchemy import Column, Date, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Sprint(TimesheetBase, Base):
    __tablename__ = "sprints"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    name = Column(String(150), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    milestone_id = Column(ID_COLUMN_TYPE, ForeignKey("milestones.id"), nullable=True)
    goal = Column(Text, nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)

    __table_args__ = (
        Index(
            "uq_sprints_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization")
    project = relationship("Project")
    milestone = relationship("Milestone")
