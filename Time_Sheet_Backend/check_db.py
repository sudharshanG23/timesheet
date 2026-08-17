import sys
import os

# Add the app directory to the python path
sys.path.append(os.path.dirname(__file__))

from app.database import SessionLocal
from app.models.department import Department, DeptManager

db = SessionLocal()
departments = db.query(Department).all()

print(f"Total departments: {len(departments)}")
for d in departments:
    managers = db.query(DeptManager).filter(DeptManager.department_id == d.id).all()
    print(f"Dept: {d.name}, Managers: {[m.manager_id for m in managers]}")

db.close()
