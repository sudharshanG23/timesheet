import sqlite3
import os

db_path = r'd:\Time_sheet\Time_Sheet_Backend\timesheet.db'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Create table
cursor.execute('''
CREATE TABLE IF NOT EXISTS dept_manager (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id INTEGER NOT NULL,
    department_id INTEGER NOT NULL,
    manager_id INTEGER NOT NULL,
    is_deleted INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
''')

conn.commit()

# Copy existing managers
cursor.execute('SELECT id, organization_id, manager_id FROM departments WHERE manager_id IS NOT NULL')
rows = cursor.fetchall()
for dept_id, org_id, manager_id in rows:
    cursor.execute('SELECT id FROM dept_manager WHERE department_id = ? AND manager_id = ?', (dept_id, manager_id))
    if not cursor.fetchone():
        cursor.execute('INSERT INTO dept_manager (organization_id, department_id, manager_id) VALUES (?, ?, ?)', (org_id, dept_id, manager_id))

conn.commit()
conn.close()

print('Created dept_manager table and migrated data')
