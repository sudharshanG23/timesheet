from app.database import Base, engine
from app.models import *

print("Registered tables in Base.metadata:")
tables = Base.metadata.tables.keys()
for t in sorted(tables):
    if "attendance" in t or "leave" in t:
        print("-->", t)

print("Total tables in metadata:", len(tables))

print("Creating tables...")
Base.metadata.create_all(bind=engine)
print("Done.")
