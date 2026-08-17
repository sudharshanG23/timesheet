import sqlite3
import os

db_path = r"c:\Users\ASHISH\Desktop\LightIDEA (2)\LightIDEA\backend\timesheet.db"
output_file = r"c:\Users\ASHISH\Desktop\LightIDEA (2)\LightIDEA\backend\fast_check_output.txt"

with open(output_file, "w", encoding="utf-8") as f:
    f.write("Starting script...\n")
    if not os.path.exists(db_path):
        f.write(f"Error: {db_path} does not exist\n")
    else:
        try:
            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            c.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [r[0] for r in c.fetchall()]
            f.write(f"Tables: {tables}\n")
            
            if "roles" in tables:
                c.execute("SELECT id, slug, name, is_deleted FROM roles WHERE is_deleted = 0")
                f.write("\nActive Roles:\n")
                for row in c.fetchall():
                    f.write(f"{row}\n")
                    
            if "users" in tables:
                c.execute("SELECT id, name, email, role_id, is_deleted FROM users ORDER BY id DESC LIMIT 10")
                f.write("\nLatest Users:\n")
                for row in c.fetchall():
                    f.write(f"{row}\n")
            conn.close()
        except Exception as e:
            f.write(f"Error: {e}\n")
    f.write("Done!\n")
