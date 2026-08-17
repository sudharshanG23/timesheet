import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import User, Role

def check():
    db = SessionLocal()
    try:
        roles = db.query(Role).all()
        print("--- ROLES ---")
        for r in roles:
            print(f"Role: {r.name} ({r.slug}) - Accessible Pages: {r.accessible_pages}")
            
        print("\n--- USERS ---")
        users = db.query(User).all()
        for u in users:
            role_slug = u.role.slug if u.role else "None"
            print(f"User: {u.email} - Role: {role_slug}")
    finally:
        db.close()

if __name__ == "__main__":
    check()
