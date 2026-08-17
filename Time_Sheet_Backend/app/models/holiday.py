"""Holiday model."""
from sqlalchemy import Column, Date, ForeignKey, String
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class Holiday(TimesheetBase, Base):
    __tablename__ = "holidays"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    name = Column(String(150), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    date = Column(Date, nullable=False)

    organization = relationship("Organization")
