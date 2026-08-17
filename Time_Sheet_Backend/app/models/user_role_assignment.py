"""User to role assignment model for multi-role RBAC."""
from sqlalchemy import Column, ForeignKey, Index, SmallInteger, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class UserRoleAssignment(TimesheetBase, Base):
    __tablename__ = "user_role_assignments"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False, index=True)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=False, index=True)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False, index=True)
    is_primary = Column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_user_role_assignments_org_user_role_active",
            "organization_id",
            "user_id",
            "role_id",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
        Index(
            "ix_user_role_assignments_primary",
            "organization_id",
            "user_id",
            "is_primary",
        ),
    )

    organization = relationship("Organization")
    user = relationship("User", back_populates="role_assignments", foreign_keys=[user_id])
    role = relationship("Role", back_populates="user_assignments")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
