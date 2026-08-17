from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    # Check current state
    result = db.execute(text("SELECT id, email, is_admin, role_id, deleted_at FROM users")).fetchall()
    print("=== All users ===")
    for row in result:
        print(f"  id={row[0]} email={row[1]} is_admin={row[2]} role_id={row[3]} deleted_at={row[4]}")

    # Promote admin@lightidea.com to admin
    db.execute(text("UPDATE users SET is_admin = 1 WHERE email = 'admin@lightidea.com'"))
    db.commit()
    print("\n=== After fix ===")
    result2 = db.execute(text("SELECT id, email, is_admin FROM users WHERE email = 'admin@lightidea.com'")).fetchall()
    for row in result2:
        print(f"  id={row[0]} email={row[1]} is_admin={row[2]}")
    print("Done!")
finally:
    db.close()
