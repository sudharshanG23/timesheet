"""Project type model."""
from sqlalchemy import Column, ForeignKey, Index, String, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class ProjectType(TimesheetBase, Base):
    __tablename__ = "project_types"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(100), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_project_types_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="project_types")
    projects = relationship("Project", back_populates="project_type")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
