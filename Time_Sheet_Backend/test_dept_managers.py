import sys
import os

# Add the app directory to the python path
sys.path.append(os.path.dirname(__file__))

from app.database import SessionLocal
from app.models.department import Department, DeptManager
from app.models.user import User

db = SessionLocal()

# Find the first department
dept = db.query(Department).first()
if not dept:
    print("No department found")
    sys.exit(0)

print(f"Testing with dept: {dept.name} ({dept.id})")

# Find some users
users = db.query(User).limit(2).all()
manager_ids = [u.id for u in users]
print(f"Found managers: {manager_ids}")

# Clear and insert
db.query(DeptManager).filter(DeptManager.department_id == dept.id).delete()
for mid in set(manager_ids):
    db.add(DeptManager(organization_id=1, department_id=dept.id, manager_id=mid))

db.commit()

# Verify
managers = db.query(DeptManager).filter(DeptManager.department_id == dept.id).all()
print(f"Saved managers: {[m.manager_id for m in managers]}")

db.close()
