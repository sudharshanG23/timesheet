import os
from sqlalchemy import create_engine
from app.models import Base

pg_url = os.environ.get("DATABASE_URL")
if not pg_url:
    pg_url = "postgresql://lightidea_1:lightidea321@db:5432/lightidea_1"

print(f"Source PG: {pg_url}")

pg_engine = create_engine(pg_url)

sqlite_file = "/app/timesheet.db"
if os.path.exists(sqlite_file):
    os.remove(sqlite_file)

sqlite_url = f"sqlite:///{sqlite_file}"
sqlite_engine = create_engine(sqlite_url)

Base.metadata.create_all(bind=sqlite_engine)
print("SQLite schema created.")

with pg_engine.connect() as pg_conn:
    with sqlite_engine.begin() as sqlite_conn:
        for table in Base.metadata.sorted_tables:
            print(f"Copying {table.name}...")
            rows = pg_conn.execute(table.select()).fetchall()
            if not rows:
                continue
            
            # Use _mapping if available, otherwise _asdict()
            try:
                data = [dict(row._mapping) for row in rows]
            except AttributeError:
                data = [dict(row) for row in rows]
                
            sqlite_conn.execute(table.insert(), data)

print(f"Success! DB generated at {sqlite_file}")
