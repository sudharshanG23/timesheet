import sqlite3
import os

db_path = os.path.abspath("timesheet.db")
conn = sqlite3.connect(db_path)
c = conn.cursor()

c.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")
triggers = c.fetchall()

with open("triggers_dump.txt", "w", encoding="utf-8") as f:
    f.write("Triggers in timesheet.db:\n")
    for name, sql in triggers:
        f.write(f"--- {name} ---\n")
        f.write(str(sql) + "\n")

conn.close()
