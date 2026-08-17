"""Country model."""
from sqlalchemy import Column, String
from app.database import Base
from app.models.base_mixin import TimesheetBase

class Country(TimesheetBase, Base):
    __tablename__ = "countries"

    id_code = Column(String(3), nullable=False, unique=True) # e.g. USA, IND
    name = Column(String(100), nullable=False)
