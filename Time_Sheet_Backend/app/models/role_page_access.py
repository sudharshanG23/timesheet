"""Role to frontend page access assignment model."""
from sqlalchemy import Column, ForeignKey, Index, String, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class RolePageAccess(TimesheetBase, Base):
    __tablename__ = "role_page_access"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False, index=True)
    role_id = Column(ID_COLUMN_TYPE, ForeignKey("roles.id"), nullable=False, index=True)
    page_key = Column(String(100), nullable=False, index=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_role_page_access_org_role_page_active",
            "organization_id",
            "role_id",
            "page_key",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization")
    role = relationship("Role", back_populates="page_access_assignments")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])
