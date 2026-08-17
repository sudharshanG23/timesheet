"""Project setting model."""
from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class ProjectSetting(TimesheetBase, Base):
    __tablename__ = "project_settings"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False, unique=True)
    milestone = Column(Integer, default=0, nullable=False)
    epic = Column(Integer, default=0, nullable=False)
    sprint = Column(Integer, default=0, nullable=False)
    timesheet = Column(Integer, default=0, nullable=False)
    task = Column(Integer, default=0, nullable=False)

    project = relationship("Project", back_populates="settings")
