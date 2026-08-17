from app.database import SessionLocal
from sqlalchemy import text
db = SessionLocal()
print(db.execute(text("SELECT email, is_admin, role_id FROM users WHERE email = 'sgunasekaran@lightidea.org'")).fetchall())
db.close()
