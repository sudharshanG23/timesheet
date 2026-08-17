"""Client model."""
from sqlalchemy import Column, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base_mixin import ID_COLUMN_TYPE, TimesheetBase


class ProjectClient(TimesheetBase, Base):
    __tablename__ = "clients"

    organization_id = Column(ID_COLUMN_TYPE, ForeignKey("organizations.id"), nullable=False)
    client_id = Column(String(50), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    short_name = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    slug = Column(String(150), nullable=False, server_default="", index=True)
    contact_person = Column(String(150), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    billing_address = Column(Text, nullable=True)
    country_id = Column(ID_COLUMN_TYPE, ForeignKey("countries.id"), nullable=True)
    country_name = Column(String(100), nullable=True)
    created_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)
    updated_by = Column(ID_COLUMN_TYPE, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index(
            "uq_clients_org_slug_active",
            "organization_id",
            "slug",
            unique=True,
            postgresql_where=text("is_deleted = 0"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    organization = relationship("Organization", back_populates="clients")
    projects = relationship("Project", back_populates="client")
    country = relationship("Country")
    creator = relationship("User", foreign_keys=[created_by])
    updater = relationship("User", foreign_keys=[updated_by])


# Backward-compatible alias used across existing routers/tests.
Client = ProjectClient
