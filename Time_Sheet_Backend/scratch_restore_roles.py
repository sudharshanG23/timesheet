import sqlite3
import os

db_path = os.path.abspath("timesheet.db")
print("Connecting to:", db_path)
conn = sqlite3.connect(db_path, timeout=5)
c = conn.cursor()

print("Fetching triggers...")
c.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger' AND tbl_name='roles'")
triggers = c.fetchall()

dropped_count = 0
for name, sql in triggers:
    if "updated_at" not in name.lower() and "created_at" not in name.lower():
        print(f"Dropping trigger: {name}")
        c.execute(f"DROP TRIGGER IF EXISTS {name}")
        dropped_count += 1

print("Restoring soft deleted roles...")
c.execute("UPDATE roles SET is_deleted = 0, deleted_at = NULL WHERE is_deleted = 1 AND name NOT IN ('System Admin', 'Project Manager', 'Employee')")
restored_count = c.rowcount

conn.commit()
conn.close()

print(f"Dropped {dropped_count} restrictive triggers.")
print(f"Restored {restored_count} custom roles.")
