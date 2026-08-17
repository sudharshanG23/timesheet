from sqlalchemy import Column, String, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase

class ActivityLog(TimesheetBase, Base):
    __tablename__ = "activity_logs"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    module = Column(String(250), nullable=False, index=True)
    action = Column(String(250), nullable=False)
    user_id = Column(ID_COLUMN_TYPE, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    time = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    meta_value = Column(JSON, nullable=True)

    # Relationships
    organization = relationship("Organization")
    user = relationship("User")
