"""Organization model (tenant root)."""
from sqlalchemy import Column, Date, Index, SmallInteger, String, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import TimesheetBase


class Organization(TimesheetBase, Base):
    __tablename__ = "organizations"

    name = Column(String(255), nullable=False)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    domain = Column(String(255), nullable=True)
    timezone = Column(String(100), nullable=True, server_default=text("'UTC'"))
    currency = Column(String(10), nullable=True, server_default=text("'USD'"))
    subscription_plan = Column(String(50), nullable=True)
    subscription_status = Column(SmallInteger, nullable=True, server_default=text("1"))
    billing_cycle_start = Column(Date, nullable=True)

    __table_args__ = (
        Index(
            "uq_organizations_slug_active",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    roles = relationship("Role", back_populates="organization")
    department_categories = relationship("DepartmentCategory", back_populates="organization")
    departments = relationship("Department", back_populates="organization")
    users = relationship("User", back_populates="organization")
    clients = relationship("ProjectClient", back_populates="organization")
    project_types = relationship("ProjectType", back_populates="organization")
    projects = relationship("Project", back_populates="organization")
    timesheet_entries = relationship("TimesheetEntry", back_populates="organization")
    teams = relationship("Team", back_populates="organization")
