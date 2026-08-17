import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DatabaseError

from app.schema_repairs import (
    ensure_default_permissions,
    ensure_default_roles,
    ensure_strict_three_role_model,
    ensure_timesheet_workflow_schema,
    ensure_users_slug,
)


def test_strict_three_role_migration_rewrites_references_and_is_idempotent():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE organizations (id INTEGER PRIMARY KEY, is_deleted SMALLINT DEFAULT 0)"))
        conn.execute(text("""
            CREATE TABLE roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, organization_id INTEGER NOT NULL,
                name VARCHAR(100), slug VARCHAR(150), accessible_pages TEXT,
                is_admin_role SMALLINT DEFAULT 0, status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0, created_at TIMESTAMP,
                updated_at TIMESTAMP, deleted_at TIMESTAMP
            )
        """))
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, organization_id INTEGER, role_id INTEGER, user_roles INTEGER, is_admin SMALLINT DEFAULT 0)"))
        conn.execute(text("CREATE TABLE project_users (id INTEGER PRIMARY KEY, organization_id INTEGER, role_id INTEGER)"))
        conn.execute(text("CREATE TABLE project_invites (id INTEGER PRIMARY KEY, organization_id INTEGER, role_id INTEGER)"))
        conn.execute(text("INSERT INTO organizations (id) VALUES (1)"))
        conn.execute(text("""
            INSERT INTO roles (id, organization_id, name, slug) VALUES
                (1, 1, 'admin', 'admin'),
                (2, 1, 'Project Admin', 'project-admin'),
                (3, 1, 'Project User', 'project-user'),
                (4, 1, 'Manager', 'manager')
        """))
        conn.execute(text("INSERT INTO users (id, organization_id, role_id, user_roles) VALUES (1, 1, 1, 1), (2, 1, 4, 4), (3, 1, 3, 3)"))
        conn.execute(text("INSERT INTO project_users (id, organization_id, role_id) VALUES (1, 1, 2), (2, 1, 3)"))
        conn.execute(text("INSERT INTO project_invites (id, organization_id, role_id) VALUES (1, 1, 2)"))

    assert ensure_strict_three_role_model(engine) is True
    ensure_strict_three_role_model(engine)

    with engine.connect() as conn:
        roles = conn.execute(text("SELECT id, name, slug, is_admin_role FROM roles ORDER BY id")).mappings().all()
        users = conn.execute(text("SELECT role_id, user_roles, is_admin FROM users ORDER BY id")).mappings().all()
        membership_roles = conn.execute(text("SELECT role_id FROM project_users ORDER BY id")).scalars().all()

    assert [role["slug"] for role in roles] == ["system-admin", "project-manager", "employee"]
    assert roles[0]["is_admin_role"] == 1
    assert users == [
        {"role_id": 1, "user_roles": 1, "is_admin": 1},
        {"role_id": 2, "user_roles": 2, "is_admin": 0},
        {"role_id": 3, "user_roles": 3, "is_admin": 0},
    ]
    assert membership_roles == [2, 3]

    with pytest.raises(DatabaseError, match="canonical"):
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO roles (organization_id, name, slug) VALUES (1, 'Custom', 'custom-role')"))


def test_ensure_users_slug_adds_column_and_backfills_unique_values():
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE users (
                    id INTEGER PRIMARY KEY,
                    organization_id INTEGER NOT NULL,
                    name VARCHAR(150) NOT NULL,
                    is_deleted SMALLINT DEFAULT 0
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO users (id, organization_id, name, is_deleted)
                VALUES
                    (1, 1, 'Ashu Gusain', 0),
                    (2, 1, 'Ashu Gusain', 0),
                    (3, 2, 'Ashu Gusain', 0)
                """
            )
        )

    changed = ensure_users_slug(engine)

    assert changed is True

    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("users")}
    assert "slug" in columns

    with engine.begin() as conn:
        rows = conn.execute(
            text("SELECT id, organization_id, slug FROM users ORDER BY id ASC")
        ).mappings().all()

    assert rows == [
        {"id": 1, "organization_id": 1, "slug": "ashu-gusain"},
        {"id": 2, "organization_id": 1, "slug": "ashu-gusain-1"},
        {"id": 3, "organization_id": 2, "slug": "ashu-gusain"},
    ]


def test_ensure_default_roles_backfills_missing_project_manager_pages_and_permissions():
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE organizations (id INTEGER PRIMARY KEY, is_deleted SMALLINT DEFAULT 0)"))
        conn.execute(text("""
            CREATE TABLE roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id INTEGER NOT NULL,
                name VARCHAR(100),
                slug VARCHAR(150),
                accessible_pages TEXT,
                is_admin_role SMALLINT DEFAULT 0,
                status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                deleted_at TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE permissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key VARCHAR(100) NOT NULL,
                name VARCHAR(150),
                display_name VARCHAR(200),
                description TEXT,
                resource_type VARCHAR(100),
                action VARCHAR(100),
                category VARCHAR(100),
                status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                deleted_at TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE role_permissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                permission_id INTEGER NOT NULL,
                status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                deleted_at TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE role_page_access (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                page_key VARCHAR(100) NOT NULL,
                status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                deleted_at TIMESTAMP
            )
        """))
        conn.execute(text("INSERT INTO organizations (id) VALUES (1)"))
        conn.execute(text("""
            INSERT INTO roles (organization_id, name, slug, accessible_pages, is_admin_role, status, is_deleted)
            VALUES (1, 'Project Manager', 'project-manager', '[]', 0, 1, 0)
        """))

    assert ensure_default_permissions(engine) is True

    with engine.begin() as conn:
        role_id = conn.execute(text("SELECT id FROM roles WHERE slug = 'project-manager'")).scalar_one()
        milestone_view_id = conn.execute(text("SELECT id FROM permissions WHERE key = 'milestone.view'")).scalar_one()
        sprint_create_id = conn.execute(text("SELECT id FROM permissions WHERE key = 'sprint.create'")).scalar_one()
        conn.execute(text("""
            INSERT INTO role_permissions (organization_id, role_id, permission_id, status, is_deleted, created_at, updated_at)
            VALUES
                (1, :role_id, :milestone_view_id, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
                (1, :role_id, :sprint_create_id, 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """), {
            "role_id": role_id,
            "milestone_view_id": milestone_view_id,
            "sprint_create_id": sprint_create_id,
        })
        conn.execute(text("""
            INSERT INTO role_page_access (organization_id, role_id, page_key, status, is_deleted, created_at, updated_at)
            VALUES
                (1, :role_id, 'home', 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP),
                (1, :role_id, 'sprints', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """), {"role_id": role_id})

    changed = ensure_default_roles(engine)

    assert changed is True

    with engine.connect() as conn:
        pages = conn.execute(text("""
            SELECT page_key
            FROM role_page_access
            WHERE role_id = (SELECT id FROM roles WHERE slug = 'project-manager')
              AND COALESCE(is_deleted, 0) = 0
            ORDER BY page_key
        """)).scalars().all()
        permissions = conn.execute(text("""
            SELECT p.key
            FROM role_permissions rp
            JOIN permissions p ON p.id = rp.permission_id
            WHERE rp.role_id = (SELECT id FROM roles WHERE slug = 'project-manager')
              AND COALESCE(rp.is_deleted, 0) = 0
            ORDER BY p.key
        """)).scalars().all()

    assert "project" in pages
    assert "sprints" in pages
    assert "milestone.create" in permissions
    assert "sprint.create" in permissions


def test_ensure_timesheet_workflow_schema_repairs_legacy_approval_tables():
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE timesheets (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE time_entries (id VARCHAR(36) PRIMARY KEY)"))
        conn.execute(
            text(
                "CREATE TABLE timesheet_approvals ("
                "id VARCHAR(36) PRIMARY KEY, timesheet_id VARCHAR(36) NOT NULL)"
            )
        )
        conn.execute(
            text(
                "CREATE TABLE timesheet_row_approvals ("
                "id VARCHAR(36) PRIMARY KEY, timesheet_id VARCHAR(36) NOT NULL)"
            )
        )

    changed = ensure_timesheet_workflow_schema(engine)

    assert changed is True
    inspector = inspect(engine)
    time_entry_columns = {column["name"] for column in inspector.get_columns("time_entries")}
    approval_columns = {column["name"] for column in inspector.get_columns("timesheet_approvals")}
    row_approval_columns = {column["name"] for column in inspector.get_columns("timesheet_row_approvals")}
    assert {
        "task_name", "milestone_id", "sprint_id", "epic_id", "expenditure_type", "line_key", "line_order"
    }.issubset(time_entry_columns)
    assert {
        "approver_user_id", "actor_user_id", "decision", "comment", "created_at", "acted_at"
    }.issubset(approval_columns)
    assert {
        "line_key", "approver_user_id", "actor_user_id", "decision", "comment", "created_at", "acted_at"
    }.issubset(row_approval_columns)
