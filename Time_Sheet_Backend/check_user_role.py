from app.database import SessionLocal
from sqlalchemy import text

db = SessionLocal()
try:
    result = db.execute(text("SELECT u.email, r.name, r.slug FROM users u JOIN roles r ON u.role_id = r.id WHERE u.email = 'sgunasekaran@lightidea.org'")).fetchall()
    print("USER ROLE:", result)
finally:
    db.close()
