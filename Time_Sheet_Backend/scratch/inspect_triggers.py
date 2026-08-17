import sqlite3
import os

db_path = os.path.abspath("timesheet.db")
print("Using database path:", db_path)

conn = sqlite3.connect(db_path)
c = conn.cursor()

# Get triggers
c.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")
triggers = c.fetchall()
print("\n--- TRIGGERS ---")
for name, sql in triggers:
    print(f"Trigger Name: {name}")
    print(f"SQL: {sql}\n")

# Get schema of roles table
c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='roles'")
roles_schema = c.fetchall()
print("\n--- ROLES SCHEMA ---")
for r in roles_schema:
    print(r[0])

conn.close()
