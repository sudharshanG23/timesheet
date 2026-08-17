"""Organisation key-value settings model."""
from sqlalchemy import Column, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class OrgSetting(TimesheetBase, Base):
    __tablename__ = "settings"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    key = Column(String(100), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    value = Column(Text, nullable=True)

    organization = relationship("Organization")
