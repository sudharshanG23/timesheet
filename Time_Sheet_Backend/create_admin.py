"""Idempotent Organization Admin bootstrap script.

The admin password is sourced from the ``ADMIN_BOOTSTRAP_PASSWORD`` environment
variable. If unset, a cryptographically random password is generated and the
new user is flagged with ``force_password_reset=1`` so the operator MUST reset
it on first login. The password is **never** printed to stdout — deliver it
out-of-band (password manager, secret store, encrypted chat) and rotate it
immediately on first login.
"""
import json
import os

from app.constants import get_bootstrap_password
from app.database import SessionLocal
from app.models import Role, User
from app.utils import get_password_hash


db = SessionLocal()

# 1. Ensure the Organization Admin role exists
role_slug = "system-admin"
role_name = "System Admin"
role = db.query(Role).filter(Role.slug == role_slug).first()

if not role:
    print(f"Creating role: {role_name}")
    pages = [
        "home", "masters", "departments", "department_categories", "clients",
        "project_types", "projects", "roles", "employees", "project", "milestones",
        "sprints", "epics", "project_users", "tasks", "reports", "extras",
        "org_settings", "teams", "my_time", "my_expense", "approvals",
        "manager_dashboards", "executive_dashboards", "capacity", "templates",
        "automation", "ai", "support", "holidays", "timesheet_entries",
        "task_statuses",
    ]
    role = Role(
        organization_id=1,
        name=role_name,
        slug=role_slug,
        accessible_pages=json.dumps(pages),
        is_admin_role=1,
    )
    db.add(role)
    db.commit()
    db.refresh(role)
else:
    print(f"Role '{role_name}' already exists.")

# 2. Create / update the user
email = os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "user@gmail.com").strip().lower()
password_from_env = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "").strip()
password = get_bootstrap_password()
password_source = "ADMIN_BOOTSTRAP_PASSWORD env var" if password_from_env else "auto-generated"
# Auto-generated passwords MUST be reset by the operator on first login.
force_reset = 0 if password_from_env else 1

user = db.query(User).filter(User.email == email).first()

if not user:
    print(f"Creating Organization Admin user: {email}")
    user = User(
        organization_id=1,
        name="Org Admin",
        first_name="Org",
        last_name="Admin",
        email=email,
        password=get_password_hash(password),
        role_id=role.id,
        user_roles=role.id,
        department_id=1,
        designation="System Admin",
        employment_type="Full-time",
        employee_id_display="ADMIN001",
        is_admin=1,
        status=1,
        slug="org-admin",
        force_password_reset=force_reset,
    )
    db.add(user)
    db.commit()
    print(
        f"User '{email}' created. Password source: {password_source}. "
        "Deliver the credentials out-of-band; do NOT log them."
    )
    if force_reset:
        print(
            "force_password_reset=1 set: the admin must change the password on first login."
        )
else:
    print(
        f"User {email} already exists. Updating role + admin flag (password unchanged)."
    )
    user.role_id = role.id
    user.user_roles = role.id
    user.is_admin = 1
    db.commit()
    print("User updated successfully.")

db.close()
