import sqlite3
conn = sqlite3.connect('timesheet.db')
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
print(f'Total tables: {len(tables)}')
for t in tables:
    print(t[0])
conn.close()
