"""Explicit non-production seeder for the three RBAC verification accounts."""
from __future__ import annotations

import os
from datetime import datetime

from app.config import get_settings
from app.database import SessionLocal
from app.models import Department, Organization, Project, ProjectUser, Role, User
from app.services.permission_service import PermissionService
from app.utils import get_password_hash


ACCOUNT_SPECS = (
    ("system-admin", "System Admin Demo", "system.admin@lightidea.test", "DEMO_SYSTEM_ADMIN_PASSWORD"),
    ("project-manager", "Project Manager Demo", "project.manager@lightidea.test", "DEMO_PROJECT_MANAGER_PASSWORD"),
    ("employee", "Employee Demo", "employee@lightidea.test", "DEMO_EMPLOYEE_PASSWORD"),
)


def seed() -> None:
    settings = get_settings()
    if settings.app_env.strip().lower() in {"production", "prod"}:
        raise RuntimeError("Demo credentials cannot be seeded in production")

    passwords = {env_name: os.environ.get(env_name, "").strip() for *_, env_name in ACCOUNT_SPECS}
    missing = [name for name, value in passwords.items() if not value]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    db = SessionLocal()
    try:
        organization = db.query(Organization).filter(Organization.is_deleted == 0).order_by(Organization.id).first()
        department = db.query(Department).filter(Department.is_deleted == 0).order_by(Department.id).first()
        if organization is None or department is None:
            raise RuntimeError("An organization and department must exist before seeding demo users")

        roles = {
            role.slug: role
            for role in db.query(Role).filter(
                Role.organization_id == organization.id,
                Role.slug.in_(("system-admin", "project-manager", "employee")),
                Role.is_deleted == 0,
            ).all()
        }
        if set(roles) != {"system-admin", "project-manager", "employee"}:
            raise RuntimeError("Run the strict three-role migration before seeding demo users")

        now = datetime.utcnow()
        users: dict[str, User] = {}
        for role_slug, display_name, email, env_name in ACCOUNT_SPECS:
            first_name, last_name = display_name.split(" ", 1)
            user = db.query(User).filter(User.email == email).first()
            if user is None:
                user = User(
                    organization_id=organization.id,
                    name=display_name,
                    first_name=first_name,
                    last_name=last_name,
                    slug=email.replace("@", "-at-").replace(".", "-"),
                    email=email,
                    password=get_password_hash(passwords[env_name]),
                    role_id=roles[role_slug].id,
                    user_roles=roles[role_slug].id,
                    department_id=department.id,
                    designation=roles[role_slug].name,
                    employment_type="Full-Time",
                    employee_id_display=f"DEMO-{role_slug.upper()}",
                    status=1,
                    is_deleted=0,
                    created_at=now,
                    updated_at=now,
                )
                db.add(user)
                db.flush()
            user.password = get_password_hash(passwords[env_name])
            user.role_id = roles[role_slug].id
            user.user_roles = roles[role_slug].id
            user.is_admin = 1 if role_slug == "system-admin" else 0
            user.force_password_reset = 0
            user.status = 1
            user.is_deleted = 0
            user.deleted_at = None
            PermissionService(db).set_user_roles(
                user,
                [roles[role_slug].id],
                primary_role_id=roles[role_slug].id,
                actor_id=user.id,
            )
            users[role_slug] = user

        project = db.query(Project).filter(Project.id == 1, Project.is_deleted == 0).first()
        if project is not None:
            for role_slug in ("project-manager", "employee"):
                user = users[role_slug]
                membership = db.query(ProjectUser).filter(
                    ProjectUser.project_id == project.id,
                    ProjectUser.user_id == user.id,
                    ProjectUser.is_deleted == 0,
                ).first()
                if membership is None:
                    membership = ProjectUser(
                        organization_id=organization.id,
                        project_id=project.id,
                        user_id=user.id,
                        created_at=now,
                        updated_at=now,
                        status=1,
                        is_deleted=0,
                    )
                    db.add(membership)
                membership.role_id = roles[role_slug].id
                membership.reporting_to = users["project-manager"].id if role_slug == "employee" else None
                membership.status = 1

        db.commit()
        print("Seeded three RBAC demo accounts.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
