"""Project invitation model."""
from sqlalchemy import Column, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE


class ProjectInvite(Base):
    __tablename__ = "project_invites"

    id = Column(ID_COLUMN_TYPE, primary_key=True, autoincrement=True)
    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    project_id = Column(ID_COLUMN_TYPE, ForeignKey("projects.id"), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False)
    reporting_to = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    invitation_code = Column(String(64), nullable=False, unique=True)
    invite_date = Column(DateTime, nullable=False)
    expire_date = Column(DateTime, nullable=False)
    status = Column(String(20), nullable=False, server_default=text("'pending'"))
    invited_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)

    __table_args__ = (
        Index("ix_project_invites_org_project_status", "organization_id", "project_id", "status"),
    )

    organization = relationship("Organization")
    project = relationship("Project")
    role = relationship("Role")
    inviter = relationship("User", foreign_keys=[invited_by], backref="project_invites_sent")
    reporting_manager = relationship("User", foreign_keys=[reporting_to], backref="project_invites_reporting")
