import sys
import os

# Ensure the root folder is in python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import SessionLocal
from app.models import User, ProjectClient, Project, Department, Role
from app.routers.users import _generate_employee_id
from app.routers.projects import _generate_project_code
from app.routers.clients import _generate_client_id

def test_id_generation():
    db = SessionLocal()
    try:
        print("--- Testing ID Generation ---")
        
        # Test Employee ID generation
        emp_id_uae = _generate_employee_id(db, "UAE")
        emp_id_ind = _generate_employee_id(db, "IND")
        emp_id_glob = _generate_employee_id(db, None)
        
        print(f"Generated UAE Employee ID: {emp_id_uae}")
        print(f"Generated IND Employee ID: {emp_id_ind}")
        print(f"Generated Global Employee ID: {emp_id_glob}")
        
        # Test Project Code generation
        proj_code_uae = _generate_project_code(db, "UAE")
        proj_code_ind = _generate_project_code(db, "IND")
        proj_code_glob = _generate_project_code(db, None)
        
        print(f"Generated UAE Project Code: {proj_code_uae}")
        print(f"Generated IND Project Code: {proj_code_ind}")
        print(f"Generated Global Project Code: {proj_code_glob}")
        
        # Test Client ID generation
        client_id_seq = _generate_client_id(db)
        print(f"Generated Client ID: {client_id_seq}")
        
        # Validate formatting requirements
        assert emp_id_uae.startswith("EMPUAE")
        assert emp_id_ind.startswith("EMPIND")
        assert proj_code_uae.startswith("PROUAE")
        assert proj_code_ind.startswith("PROIND")
        assert client_id_seq.startswith("CLT")
        
        print("\nAll ID generation test assertions PASSED!")
    finally:
        db.close()

if __name__ == "__main__":
    test_id_generation()
