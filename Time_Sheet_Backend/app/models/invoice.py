"""Invoice model for billing reports."""
from datetime import date, datetime
from sqlalchemy import BigInteger, Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class Invoice(Base):
    """Invoice model for tracking client billing invoices."""

    __tablename__ = "invoices"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    organization_id = Column(BigInteger, nullable=True, index=True)

    # Invoice reference
    invoice_number = Column(String(100), nullable=True, index=True)

    # Parties
    client_id = Column(BigInteger, ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id = Column(BigInteger, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)

    # Dates
    issue_date = Column(Date, nullable=True, index=True)
    due_date = Column(Date, nullable=True)

    # Financials
    subtotal = Column(Numeric(14, 2), default=0.0)
    total_amount = Column(Numeric(14, 2), default=0.0)
    currency = Column(String(10), default="USD")

    # Status: draft | sent | paid | overdue
    invoice_status = Column(String(20), default="draft", index=True)

    # Notes
    notes = Column(Text, nullable=True)

    # Payment
    paid_at = Column(DateTime, nullable=True)

    # Soft delete
    is_deleted = Column(Integer, default=0)

    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    client = relationship("ProjectClient", foreign_keys=[client_id])
    project = relationship("Project", foreign_keys=[project_id])
