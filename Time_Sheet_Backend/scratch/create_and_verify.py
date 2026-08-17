from app.database import Base, engine
from app.models import *

Base.metadata.create_all(bind=engine)
print("Tables created successfully")

import sqlite3
conn = sqlite3.connect("timesheet.db")
c = conn.cursor()
c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='project_settings'")
print("project_settings exists:", bool(c.fetchall()))
c.execute("PRAGMA table_info(project_settings)")
for r in c.fetchall():
    print(f"  {r}")

c.execute("PRAGMA index_list(project_settings)")
for idx in c.fetchall():
    print(f"  Index: {idx}")

c.execute("PRAGMA foreign_key_list(project_settings)")
for fk in c.fetchall():
    print(f"  FK: {fk}")

conn.close()
