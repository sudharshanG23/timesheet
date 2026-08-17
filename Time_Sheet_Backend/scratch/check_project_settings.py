import sqlite3

conn = sqlite3.connect("timesheet.db")
cursor = conn.cursor()

# Check if table exists
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='project_settings'")
result = cursor.fetchall()
print("Table exists:", bool(result))

# Show columns
cursor.execute("PRAGMA table_info(project_settings)")
rows = cursor.fetchall()
print("\nColumns:")
for row in rows:
    print(f"  {row}")

# Show CREATE SQL
cursor.execute("SELECT sql FROM sqlite_master WHERE name='project_settings'")
create_sql = cursor.fetchone()
print("\nCREATE SQL:", create_sql)

# Check unique index on project_id
cursor.execute("PRAGMA index_list(project_settings)")
indexes = cursor.fetchall()
print("\nIndexes:")
for idx in indexes:
    print(f"  {idx}")
    cursor.execute(f"PRAGMA index_info('{idx[1]}')")
    idx_cols = cursor.fetchall()
    for col in idx_cols:
        print(f"    Column: {col}")

# Check foreign keys
cursor.execute("PRAGMA foreign_key_list(project_settings)")
fks = cursor.fetchall()
print("\nForeign Keys:")
for fk in fks:
    print(f"  {fk}")

# Count rows
cursor.execute("SELECT COUNT(*) FROM project_settings")
count = cursor.fetchone()
print(f"\nRow count: {count[0]}")

# Sample data
cursor.execute("SELECT * FROM project_settings LIMIT 5")
sample = cursor.fetchall()
print(f"\nSample data (first 5 rows):")
for s in sample:
    print(f"  {s}")

conn.close()
