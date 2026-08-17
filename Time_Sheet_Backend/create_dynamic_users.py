from __future__ import annotations
import secrets
import string
import sys
from app.database import SessionLocal
from app.models import Department, Organization, Role, User
from app.services.permission_service import PermissionService
from app.utils import get_password_hash

def generate_password(length=12):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

def create_users():
    db = SessionLocal()
    try:
        organization = db.query(Organization).filter(Organization.is_deleted == 0).order_by(Organization.id).first()
        department = db.query(Department).filter(Department.is_deleted == 0).order_by(Department.id).first()
        
        if not organization or not department:
            print("Error: Missing organization or department.")
            return

        # Fetch roles dynamically by name or slug from the database
        pm_role = db.query(Role).filter(
            Role.organization_id == organization.id,
            Role.is_deleted == 0,
            (Role.slug == "project-manager") | (Role.name.ilike("%project manager%"))
        ).first()

        emp_role = db.query(Role).filter(
            Role.organization_id == organization.id,
            Role.is_deleted == 0,
            (Role.slug == "employee") | (Role.name.ilike("%employee%"))
        ).first()

        if not pm_role:
            print("Error: Project Manager role not found in database.")
            return
        if not emp_role:
            print("Error: Employee role not found in database.")
            return

        # Generate credentials
        pm_email = f"pm_{secrets.token_hex(4)}@lightidea.test"
        pm_password = generate_password()
        
        emp_email = f"emp_{secrets.token_hex(4)}@lightidea.test"
        emp_password = generate_password()

        # Create Project Manager User
        pm_user = User(
            organization_id=organization.id,
            name="Dynamic PM User",
            first_name="Dynamic",
            last_name="PM",
            slug=pm_email.replace("@", "-at-").replace(".", "-"),
            email=pm_email,
            password=get_password_hash(pm_password),
            role_id=pm_role.id,
            user_roles=pm_role.id,
            department_id=department.id,
            designation=pm_role.name,
            employment_type="Full-Time",
            employee_id_display=f"EMP-PM-{secrets.token_hex(2).upper()}",
            status=1,
            is_deleted=0,
            is_admin=0,
            force_password_reset=0
        )
        db.add(pm_user)
        db.flush()

        PermissionService(db).set_user_roles(
            pm_user,
            [pm_role.id],
            primary_role_id=pm_role.id,
            actor_id=pm_user.id
        )

        # Create Employee User
        emp_user = User(
            organization_id=organization.id,
            name="Dynamic Employee User",
            first_name="Dynamic",
            last_name="Employee",
            slug=emp_email.replace("@", "-at-").replace(".", "-"),
            email=emp_email,
            password=get_password_hash(emp_password),
            role_id=emp_role.id,
            user_roles=emp_role.id,
            department_id=department.id,
            designation=emp_role.name,
            employment_type="Full-Time",
            employee_id_display=f"EMP-DEV-{secrets.token_hex(2).upper()}",
            status=1,
            is_deleted=0,
            is_admin=0,
            force_password_reset=0
        )
        db.add(emp_user)
        db.flush()

        PermissionService(db).set_user_roles(
            emp_user,
            [emp_role.id],
            primary_role_id=emp_role.id,
            actor_id=emp_user.id
        )

        db.commit()
        
        print("Success: Users created dynamically.")
        print(f"PM_EMAIL: {pm_email}")
        print(f"PM_PASSWORD: {pm_password}")
        print(f"EMP_EMAIL: {emp_email}")
        print(f"EMP_PASSWORD: {emp_password}")

    except Exception as e:
        db.rollback()
        print(f"Error occurred: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    create_users()
