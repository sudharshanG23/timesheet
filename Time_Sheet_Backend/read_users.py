import sqlite3
conn = sqlite3.connect("timesheet.db")
c = conn.cursor()
c.execute("SELECT id, name, email, role_id FROM users WHERE is_deleted = 0 ORDER BY id DESC LIMIT 10")
with open("created_users.txt", "w") as f:
    for row in c.fetchall():
        f.write(f"ID: {row[0]} | Name: {row[1]} | Email: {row[2]} | RoleID: {row[3]}\n")
conn.close()
print("Done")
