"""Idempotent Project Admin bootstrap script.

Same security model as ``create_admin.py``:
  * Password sourced from ``PROJECT_ADMIN_BOOTSTRAP_PASSWORD`` (or falls back
    to ``ADMIN_BOOTSTRAP_PASSWORD`` for convenience in dev).
  * If neither env var is set, a random password is generated and the user is
    flagged with ``force_password_reset=1``.
  * The plaintext password is **never** printed.
"""
import json
import os

from app.constants import get_bootstrap_password
from app.database import SessionLocal
from app.models import Role, User
from app.utils import get_password_hash


db = SessionLocal()

# 1. Ensure the Project Manager role exists
role_slug = "project-manager"
role_name = "Project Manager"
role = (
    db.query(Role)
    .filter(Role.slug == role_slug, Role.organization_id == 1)
    .first()
)

if not role:
    print(f"Creating role: {role_name}")
    role = Role(
        organization_id=1,
        name=role_name,
        slug=role_slug,
        accessible_pages=json.dumps(["home", "project", "projects", "milestones", "sprints", "epics", "tasks", "reports"]),
    )
    db.add(role)
    db.commit()
    db.refresh(role)
else:
    print(f"Role '{role_name}' already exists.")

# 2. Ensure the user exists
email = os.environ.get("PROJECT_ADMIN_BOOTSTRAP_EMAIL", "admin@lightidea.com").strip().lower()
password_from_env = (
    os.environ.get("PROJECT_ADMIN_BOOTSTRAP_PASSWORD")
    or os.environ.get("ADMIN_BOOTSTRAP_PASSWORD")
    or ""
).strip()
# Use bootstrap helper if no explicit env override.
password = password_from_env or get_bootstrap_password()
password_source = "env var" if password_from_env else "auto-generated"
force_reset = 0 if password_from_env else 1

user = db.query(User).filter(User.email == email).first()

if not user:
    print(f"Creating user: {email}")
    user = User(
        organization_id=1,
        name="Project Manager",
        email=email,
        password=get_password_hash(password),
        role_id=role.id,
        is_admin=0,
        status=1,
        slug="project-manager",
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
            "force_password_reset=1 set: the user must change the password on first login."
        )
else:
    user.role_id = role.id
    db.commit()
    print(f"User {email} already exists. Role updated (password unchanged).")

db.close()
