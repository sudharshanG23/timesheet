"""Role to permission assignment model."""
from sqlalchemy import Column, ForeignKey, Index, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class RolePermission(TimesheetBase, Base):
    __tablename__ = "role_permissions"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False, index=True)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False, index=True)
    permission_id = Column(ID_COLUMN_TYPE, ForeignKey("permissions.id"), nullable=False, index=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_role_permissions_org_role_permission_active",
            "organization_id",
            "role_id",
            "permission_id",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization")
    role = relationship("Role", back_populates="role_permissions")
    permission = relationship("Permission", back_populates="role_permissions")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
