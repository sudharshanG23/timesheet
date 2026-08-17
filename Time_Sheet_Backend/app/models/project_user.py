"""Project User association model."""
from sqlalchemy import Column, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class ProjectUser(TimesheetBase, Base):
    __tablename__ = "project_users"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=True)
    reporting_to = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    
    project = relationship("Project", backref="project_users")
    user = relationship("User", foreign_keys=[user_id], backref="project_memberships")
    role = relationship("Role")
    reporting_manager = relationship("User", foreign_keys=[reporting_to], backref="project_reportees")
    organization = relationship("Organization")
