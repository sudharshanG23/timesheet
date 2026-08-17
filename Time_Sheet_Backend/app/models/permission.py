"""Permission model."""
from sqlalchemy import Column, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import TimesheetBase


class Permission(TimesheetBase, Base):
    __tablename__ = "permissions"

    key = Column(String(100), nullable=False, unique=True)
    name = Column(String(150), nullable=True)
    display_name = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    resource_type = Column(String(100), nullable=True)
    action = Column(String(100), nullable=True)
    category = Column(String(100), nullable=True)

    role_permissions = relationship("RolePermission", back_populates="permission")
