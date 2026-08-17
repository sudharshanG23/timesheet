import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import User, Role

def check():
    db = SessionLocal()
    try:
        roles = db.query(Role).all()
        lines = []
        lines.append("--- ROLES ---")
        for r in roles:
            lines.append(f"Role: {r.name} ({r.slug}) - Accessible Pages: {r.accessible_pages}")
            
        lines.append("\n--- USERS ---")
        users = db.query(User).all()
        for u in users:
            role_slug = u.role.slug if u.role else "None"
            lines.append(f"User: {u.id} - Name: {u.name} - Email: {u.email} - Role: {role_slug} - report_to: {u.report_to}")
            
        with open("backend/scratch/out.txt", "w") as f:
            f.write("\n".join(lines))
    finally:
        db.close()

if __name__ == "__main__":
    check()
