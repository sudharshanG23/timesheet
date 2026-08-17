import os
import sys
sys.path.append(os.path.dirname(__file__))

from app.database import SessionLocal
from app.models import Role, User

db = SessionLocal()
try:
    roles = db.query(Role).filter(Role.is_deleted == 0).all()
    print("ROLES:")
    for r in roles:
        print(f"ID: {r.id} | Slug: {r.slug} | Name: {r.name}")
    
    users = db.query(User).filter(User.is_deleted == 0).order_by(User.id.desc()).limit(5).all()
    print("\nLATEST USERS:")
    for u in users:
        print(f"ID: {u.id} | Email: {u.email} | Name: {u.name} | Role ID: {u.role_id}")
finally:
    db.close()
