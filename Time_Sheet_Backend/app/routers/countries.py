"""Country reference data router."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.country import Country
from app.schemas import CountryResponse


router = APIRouter()


@router.get("", response_model=list[CountryResponse])
def list_countries(
    db: Session = Depends(get_db),
    search: str | None = Query(None),
):
    q = db.query(Country).order_by(Country.name.asc())
    if search:
        term = f"%{search}%"
        q = q.filter(
            or_(
                Country.name.ilike(term),
                Country.id_code.ilike(term),
            )
        )
    return q.all()
