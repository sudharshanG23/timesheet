"""Project model."""
from sqlalchemy import Column, Date, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Project(TimesheetBase, Base):
    __tablename__ = "projects"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(50), nullable=False)
    short_name = Column(String(50), nullable=True)
    country_code = Column(String(10), nullable=True)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    client_id = Column(ID_COLUMN_TYPE, ForeignKey("clients.id"), nullable=False)
    project_manager_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    project_type_id = Column(ID_COLUMN_TYPE, ForeignKey("project_types.id"), nullable=False)
    description = Column(Text, nullable=True)
    billing_type = Column(String(50), nullable=True)
    budget_hours = Column(Numeric(10, 2), nullable=True)
    budget_cost = Column(Numeric(15, 2), nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_projects_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="projects")
    client = relationship("ProjectClient", back_populates="projects")
    project_type = relationship("ProjectType", back_populates="projects")
    milestones = relationship("Milestone", back_populates="project")
    tasks = relationship("Task", back_populates="project")
    timesheet_entries = relationship("TimesheetEntry", back_populates="project")
    expenses = relationship("Expense", back_populates="project")
    time_entries = relationship("TimeEntry", back_populates="project")
    phases = relationship("ProjectPhase", back_populates="project")
    epics = relationship("Epic", back_populates="project")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
    project_manager = relationship("User", foreign_keys=[project_manager_id])
    settings = relationship("ProjectSetting", back_populates="project", uselist=False, cascade="all, delete-orphan")
