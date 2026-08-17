"""Role model (organization-scoped)."""
from sqlalchemy import Column, ForeignKey, Index, SmallInteger, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Role(TimesheetBase, Base):
    __tablename__ = "roles"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(100), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    accessible_pages = Column(Text, nullable=True, server_default="[]")
    # Only the fixed System Admin role grants unrestricted access.
    is_admin_role = Column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_roles_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="roles")
    users = relationship("User", back_populates="role", foreign_keys="[User.role_id]")
    role_permissions = relationship("RolePermission", back_populates="role")
    page_access_assignments = relationship("RolePageAccess", back_populates="role")
    user_assignments = relationship("UserRoleAssignment", back_populates="role")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
