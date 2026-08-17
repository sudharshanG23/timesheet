"""Soft-delete and org-scoping helpers for the Timesheet Application."""
from datetime import datetime
from sqlalchemy.orm import Session, Query


def active_query(db: Session, model):
    """Return a query filtered to non-deleted records."""
    return db.query(model).filter(model.is_deleted == 0)


def soft_delete(db: Session, record) -> None:
    """Mark a record as soft-deleted."""
    record.is_deleted = 1
    record.deleted_at = datetime.utcnow()
    db.commit()


def scope_to_org_int(query: Query, model, org_id: int) -> Query:
    """Filter query by organization_id (integer)."""
    if hasattr(model, "organization_id"):
        return query.filter(model.organization_id == org_id)
    return query
