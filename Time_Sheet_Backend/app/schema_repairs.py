"""Lightweight schema repairs for environments that lag behind the models."""
import json
import re
import unicodedata
from collections import defaultdict

from sqlalchemy import Engine, bindparam, inspect, text
from sqlalchemy.exc import SQLAlchemyError

MAX_SLUG_LENGTH = 150
SLUG_FALLBACK = "department-category"

DEFAULT_TASK_STATUSES = [
    {"name": "Backlog", "slug": "backlog", "sequence": 1, "color": "#64748B"},
    {"name": "To Do", "slug": "to-do", "sequence": 2, "color": "#6B7280"},
    {"name": "In Progress", "slug": "in-progress", "sequence": 3, "color": "#3B82F6"},
    {"name": "In Review", "slug": "in-review", "sequence": 4, "color": "#F59E0B"},
    {"name": "Ready for QA", "slug": "ready-for-qa", "sequence": 5, "color": "#8B5CF6"},
    {"name": "Blocked", "slug": "blocked", "sequence": 6, "color": "#EF4444"},
    {"name": "On Hold", "slug": "on-hold", "sequence": 7, "color": "#94A3B8"},
    {"name": "Completed", "slug": "completed", "sequence": 8, "color": "#22C55E"},
    {"name": "Cancelled", "slug": "cancelled", "sequence": 9, "color": "#71717A"},
    {"name": "Done", "slug": "done", "sequence": 10, "color": "#16A34A"},
]

CANONICAL_ROLE_DEFINITIONS = {
    "system-admin": {
        "name": "Admin",
        "is_admin_role": 1,
        "pages": [
            "home", "tasks", "reports", "help", "settings", "masters",
            "departments", "department_categories", "clients", "project_types",
            "projects", "roles", "employees", "task_statuses", "help_articles",
            "help_categories", "project", "milestones", "sprints", "epics",
            "project_users", "timesheets", "timesheet_approvals", "extras",
            "org_settings", "teams", "my_expense", "approvals",
            "manager_dashboards", "executive_dashboards", "capacity", "templates",
            "automation", "ai", "support", "holidays", "timesheet_entries",
            "email_logs", "activity_logs",
        ],
        "permissions": [],
    },
    "project-manager": {
        "name": "Project Admin",
        "is_admin_role": 0,
        "pages": ["home", "manager_dashboards", "projects", "project", "tasks", "activity_logs", "timesheets", "reports", "help", "support"],
        "permissions": [
            "employee.view", "project.view", "milestone.view", "milestone.create",
            "milestone.edit", "milestone.delete", "sprint.view", "sprint.create",
            "sprint.edit", "sprint.delete", "epic.view", "epic.create",
            "epic.edit", "epic.delete", "task_status.view", "project_user.view",
        ],
    },
    "employee": {
        "name": "Employee",
        "is_admin_role": 0,
        "pages": ["home", "tasks", "timesheets"],
        "permissions": [
            "employee.view", "project.view", "milestone.view", "sprint.view",
            "epic.view", "task_status.view",
        ],
    },
}

_SYSTEM_ADMIN_ROLE_ALIASES = {
    "admin", "org-admin", "organization-admin", "system-admin", "super-admin",
}
_PROJECT_MANAGER_ROLE_ALIASES = {
    "manager", "project-admin", "project-manager", "team-lead", "lead",
}
_EMPLOYEE_ROLE_ALIASES = {
    "employee", "project-user", "user", "member",
}


def _normalized_role_key(value) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").strip().lower()).strip("-")


def _canonical_role_key(role: dict) -> str:
    slug = _normalized_role_key(role.get("slug"))
    name = _normalized_role_key(role.get("name"))
    if int(role.get("is_admin_role") or 0) == 1 or slug in _SYSTEM_ADMIN_ROLE_ALIASES or name in _SYSTEM_ADMIN_ROLE_ALIASES:
        return "system-admin"
    if slug in _PROJECT_MANAGER_ROLE_ALIASES or name in _PROJECT_MANAGER_ROLE_ALIASES:
        return "project-manager"
    if slug in _EMPLOYEE_ROLE_ALIASES or name in _EMPLOYEE_ROLE_ALIASES:
        return "employee"
    return "employee"


def _canonical_role_aliases(role_key: str) -> set[str]:
    if role_key == "system-admin":
        return set(_SYSTEM_ADMIN_ROLE_ALIASES)
    if role_key == "project-manager":
        return set(_PROJECT_MANAGER_ROLE_ALIASES)
    if role_key == "employee":
        return set(_EMPLOYEE_ROLE_ALIASES)
    return set()


def _seed_role_pages(conn, *, organization_id: int, role_id: int, pages: list[str]) -> bool:
    if not pages:
        return False

    normalized_pages = []
    seen_pages: set[str] = set()
    for page_key in pages:
        value = str(page_key or "").strip()
        if not value or value in seen_pages:
            continue
        normalized_pages.append(value)
        seen_pages.add(value)

    if not normalized_pages:
        return False

    existing_rows = conn.execute(
        text(
            """
            SELECT id, page_key, COALESCE(status, 1) AS status, COALESCE(is_deleted, 0) AS is_deleted
            FROM role_page_access
            WHERE organization_id = :organization_id
              AND role_id = :role_id
            ORDER BY COALESCE(is_deleted, 0) ASC, id ASC
            """
        ),
        {"organization_id": organization_id, "role_id": role_id},
    ).mappings().all()
    existing_by_page: dict[str, dict] = {}
    for row in existing_rows:
        page_key = str(row.get("page_key") or "").strip()
        if not page_key or page_key in existing_by_page:
            continue
        existing_by_page[page_key] = dict(row)

    changed = False
    for page_key in normalized_pages:
        existing = existing_by_page.get(page_key)
        if existing and int(existing.get("is_deleted") or 0) == 0 and int(existing.get("status") or 0) == 1:
            continue
        if existing:
            conn.execute(
                text(
                    """
                    UPDATE role_page_access
                    SET status = 1,
                        is_deleted = 0,
                        deleted_at = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                    """
                ),
                {"id": int(existing["id"])},
            )
            changed = True
            continue
        conn.execute(
            text(
                """
                INSERT INTO role_page_access (
                    organization_id, role_id, page_key,
                    status, is_deleted, created_at, updated_at
                )
                VALUES (
                    :organization_id, :role_id, :page_key,
                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            ),
            {
                "organization_id": organization_id,
                "role_id": role_id,
                "page_key": page_key,
            },
        )
        changed = True
    return changed


def _seed_role_permissions(conn, *, organization_id: int, role_id: int, permission_keys: list[str]) -> bool:
    if not permission_keys:
        return False

    normalized_keys = []
    seen_keys: set[str] = set()
    for permission_key in permission_keys:
        value = str(permission_key or "").strip()
        if not value or value in seen_keys:
            continue
        normalized_keys.append(value)
        seen_keys.add(value)

    if not normalized_keys:
        return False

    permission_query = text(
        """
        SELECT id, key
        FROM permissions
        WHERE key IN :keys
          AND COALESCE(is_deleted, 0) = 0
        """
    ).bindparams(bindparam("keys", expanding=True))
    permission_rows = conn.execute(permission_query, {"keys": normalized_keys}).mappings().all()
    if not permission_rows:
        return False

    permission_ids = [int(row["id"]) for row in permission_rows]
    existing_rows = conn.execute(
        text(
            """
            SELECT id, permission_id, COALESCE(status, 1) AS status, COALESCE(is_deleted, 0) AS is_deleted
            FROM role_permissions
            WHERE organization_id = :organization_id
              AND role_id = :role_id
              AND permission_id IN :permission_ids
            ORDER BY COALESCE(is_deleted, 0) ASC, id ASC
            """
        ).bindparams(bindparam("permission_ids", expanding=True)),
        {"organization_id": organization_id, "role_id": role_id, "permission_ids": permission_ids},
    ).mappings().all()
    existing_by_permission: dict[int, dict] = {}
    for row in existing_rows:
        permission_id = int(row["permission_id"])
        if permission_id in existing_by_permission:
            continue
        existing_by_permission[permission_id] = dict(row)

    changed = False
    for permission_row in permission_rows:
        permission_id = int(permission_row["id"])
        existing = existing_by_permission.get(permission_id)
        if existing and int(existing.get("is_deleted") or 0) == 0 and int(existing.get("status") or 0) == 1:
            continue
        if existing:
            conn.execute(
                text(
                    """
                    UPDATE role_permissions
                    SET status = 1,
                        is_deleted = 0,
                        deleted_at = NULL,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                    """
                ),
                {"id": int(existing["id"])},
            )
            changed = True
            continue

        conn.execute(
            text(
                """
                INSERT INTO role_permissions (
                    organization_id, role_id, permission_id,
                    status, is_deleted, created_at, updated_at
                )
                VALUES (
                    :organization_id, :role_id, :permission_id,
                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            ),
            {
                "organization_id": organization_id,
                "role_id": role_id,
                "permission_id": permission_id,
            },
        )
        changed = True

    return changed


def ensure_default_roles(engine: Engine) -> bool:
    """Seed and normalize the default role baselines without deleting custom roles."""
    from app.services.permission_catalog import normalize_accessible_pages, resolve_canonical_role_key

    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        required = {"organizations", "roles"}
        if not all(inspector.has_table(table) for table in required):
            return False

        has_role_page_access = inspector.has_table("role_page_access")
        has_role_permissions = inspector.has_table("role_permissions")

        org_rows = conn.execute(
            text("SELECT id FROM organizations WHERE COALESCE(is_deleted, 0) = 0")
        ).mappings().all()

        for org in org_rows:
            org_id = int(org["id"])
            role_rows = conn.execute(
                text(
                    """
                    SELECT id, name, slug, accessible_pages, is_admin_role, is_deleted
                    FROM roles
                    WHERE organization_id = :org_id
                    ORDER BY id ASC
                    """
                ),
                {"org_id": org_id},
            ).mappings().all()

            for canonical_slug, definition in CANONICAL_ROLE_DEFINITIONS.items():
                role_row = None

                for candidate in role_rows:
                    if int(candidate.get("is_deleted") or 0) == 0 and _normalized_role_key(candidate.get("slug")) == canonical_slug:
                        role_row = candidate
                        break

                if role_row is None:
                    aliases = _canonical_role_aliases(canonical_slug) | {
                        canonical_slug,
                        _normalized_role_key(definition["name"]),
                    }
                    for candidate in role_rows:
                        if resolve_canonical_role_key(
                            role_name=candidate.get("name"),
                            role_slug=candidate.get("slug"),
                            is_admin_role=candidate.get("is_admin_role"),
                        ) != canonical_slug:
                            continue
                        if _normalized_role_key(candidate.get("slug")) in aliases or _normalized_role_key(candidate.get("name")) in aliases:
                            role_row = candidate
                            break

                role_id = None
                if role_row is None:
                    accessible_pages = json.dumps(definition["pages"])
                    if conn.dialect.name == "postgresql":
                        role_id = conn.execute(
                            text(
                                """
                                INSERT INTO roles (
                                    organization_id, name, slug, accessible_pages, is_admin_role,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :org_id, :name, :slug, :accessible_pages, :is_admin_role,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                RETURNING id
                                """
                            ),
                            {
                                "org_id": org_id,
                                "name": definition["name"],
                                "slug": canonical_slug,
                                "accessible_pages": accessible_pages,
                                "is_admin_role": definition["is_admin_role"],
                            },
                        ).scalar()
                    else:
                        conn.execute(
                            text(
                                """
                                INSERT INTO roles (
                                    organization_id, name, slug, accessible_pages, is_admin_role,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :org_id, :name, :slug, :accessible_pages, :is_admin_role,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                """
                            ),
                            {
                                "org_id": org_id,
                                "name": definition["name"],
                                "slug": canonical_slug,
                                "accessible_pages": accessible_pages,
                                "is_admin_role": definition["is_admin_role"],
                            },
                        )
                        role_id = conn.execute(text("SELECT last_insert_rowid()")).scalar()
                    changed = True
                else:
                    role_id = int(role_row["id"])
                    updates = {}
                    if int(role_row.get("is_deleted") or 0) == 1:
                        updates["is_deleted"] = 0
                        updates["deleted_at"] = None
                        updates["status"] = 1
                    if _normalized_role_key(role_row.get("slug")) != canonical_slug:
                        updates["slug"] = canonical_slug
                    if str(role_row.get("name") or "").strip() != definition["name"]:
                        updates["name"] = definition["name"]
                    if int(role_row.get("is_admin_role") or 0) != int(definition["is_admin_role"]):
                        updates["is_admin_role"] = definition["is_admin_role"]

                    pages = normalize_accessible_pages(role_row.get("accessible_pages"))
                    if not pages:
                        pages = list(definition["pages"])
                        updates["accessible_pages"] = json.dumps(pages)

                    if updates:
                        set_sql = ", ".join(f"{field} = :{field}" for field in updates.keys())
                        conn.execute(
                            text(f"UPDATE roles SET {set_sql}, updated_at = CURRENT_TIMESTAMP WHERE id = :id"),
                            {**updates, "id": role_id},
                        )
                        changed = True
                    else:
                        pages = normalize_accessible_pages(role_row.get("accessible_pages"))

                    if has_role_page_access and pages:
                        changed = _seed_role_pages(
                            conn,
                            organization_id=org_id,
                            role_id=role_id,
                            pages=pages,
                        ) or changed
                    if has_role_permissions:
                        changed = _seed_role_permissions(
                            conn,
                            organization_id=org_id,
                            role_id=role_id,
                            permission_keys=list(definition["permissions"]),
                        ) or changed
                    continue

                if has_role_page_access:
                    changed = _seed_role_pages(
                        conn,
                        organization_id=org_id,
                        role_id=int(role_id),
                        pages=list(definition["pages"]),
                    ) or changed
                if has_role_permissions:
                    changed = _seed_role_permissions(
                        conn,
                        organization_id=org_id,
                        role_id=int(role_id),
                        permission_keys=list(definition["permissions"]),
                    ) or changed

    return changed


def enforce_three_roles_only(engine: Engine) -> bool:
    """Compatibility wrapper retained for older imports.

    The role system is now non-destructive: we only ensure default roles exist
    and preserve custom roles.
    """
    return ensure_default_roles(engine)


def ensure_strict_three_role_model(engine: Engine) -> bool:
    """Legacy repair that collapses roles to the three canonical records.

    This helper is retained for older tests and one-off migrations that expect
    strict role enforcement. Normal startup should use ``ensure_default_roles``
    so custom roles are preserved.
    """
    canonical_order = ["system-admin", "project-manager", "employee"]
    changed = False

    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("organizations") or not inspector.has_table("roles"):
            return False

        role_columns = {column["name"] for column in inspector.get_columns("roles")}
        user_columns = {column["name"] for column in inspector.get_columns("users")} if inspector.has_table("users") else set()
        reference_tables = [
            table_name
            for table_name in ("users", "project_users", "project_invites")
            if inspector.has_table(table_name) and "role_id" in {column["name"] for column in inspector.get_columns(table_name)}
        ]

        org_rows = conn.execute(
            text("SELECT id FROM organizations WHERE COALESCE(is_deleted, 0) = 0 ORDER BY id")
        ).mappings().all()

        for org in org_rows:
            org_id = int(org["id"])
            roles = conn.execute(
                text(
                    """
                    SELECT id, name, slug, accessible_pages, is_admin_role, is_deleted
                    FROM roles
                    WHERE organization_id = :org_id
                    ORDER BY id ASC
                    """
                ),
                {"org_id": org_id},
            ).mappings().all()

            by_key: dict[str, list[dict]] = {key: [] for key in canonical_order}
            for role in roles:
                by_key[_canonical_role_key(dict(role))].append(dict(role))

            canonical_ids: dict[str, int] = {}
            for key in canonical_order:
                definition = CANONICAL_ROLE_DEFINITIONS[key]
                candidates = by_key[key]
                role = candidates[0] if candidates else None

                if role is None:
                    params = {
                        "org_id": org_id,
                        "name": definition["name"],
                        "slug": key,
                        "accessible_pages": json.dumps(definition["pages"]),
                        "is_admin_role": definition["is_admin_role"],
                    }
                    if conn.dialect.name == "postgresql":
                        role_id = conn.execute(
                            text(
                                """
                                INSERT INTO roles (
                                    organization_id, name, slug, accessible_pages, is_admin_role,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :org_id, :name, :slug, :accessible_pages, :is_admin_role,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                RETURNING id
                                """
                            ),
                            params,
                        ).scalar()
                    else:
                        conn.execute(
                            text(
                                """
                                INSERT INTO roles (
                                    organization_id, name, slug, accessible_pages, is_admin_role,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :org_id, :name, :slug, :accessible_pages, :is_admin_role,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                """
                            ),
                            params,
                        )
                        role_id = conn.execute(text("SELECT last_insert_rowid()")).scalar()
                    canonical_ids[key] = int(role_id)
                    changed = True
                    continue

                role_id = int(role["id"])
                canonical_ids[key] = role_id
                updates = {}
                if role.get("name") != definition["name"]:
                    updates["name"] = definition["name"]
                if _normalized_role_key(role.get("slug")) != key:
                    updates["slug"] = key
                if "is_admin_role" in role_columns and int(role.get("is_admin_role") or 0) != int(definition["is_admin_role"]):
                    updates["is_admin_role"] = definition["is_admin_role"]
                if "accessible_pages" in role_columns:
                    expected_pages = json.dumps(definition["pages"])
                    if not role.get("accessible_pages"):
                        updates["accessible_pages"] = expected_pages
                if "is_deleted" in role_columns and int(role.get("is_deleted") or 0) != 0:
                    updates["is_deleted"] = 0
                if updates:
                    set_sql = ", ".join(f"{field} = :{field}" for field in updates)
                    if "updated_at" in role_columns:
                        set_sql = f"{set_sql}, updated_at = CURRENT_TIMESTAMP"
                    conn.execute(
                        text(f"UPDATE roles SET {set_sql} WHERE id = :id"),
                        {**updates, "id": role_id},
                    )
                    changed = True

            old_to_new = {}
            for key, roles_for_key in by_key.items():
                target_id = canonical_ids[key]
                for role in roles_for_key:
                    old_to_new[int(role["id"])] = target_id

            for old_id, new_id in old_to_new.items():
                if old_id == new_id:
                    continue
                for table_name in reference_tables:
                    result = conn.execute(
                        text(f"UPDATE {table_name} SET role_id = :new_id WHERE organization_id = :org_id AND role_id = :old_id"),
                        {"new_id": new_id, "old_id": old_id, "org_id": org_id},
                    )
                    changed = (result.rowcount or 0) > 0 or changed
                if "user_roles" in user_columns:
                    result = conn.execute(
                        text("UPDATE users SET user_roles = :new_id WHERE organization_id = :org_id AND user_roles = :old_id"),
                        {"new_id": new_id, "old_id": old_id, "org_id": org_id},
                    )
                    changed = (result.rowcount or 0) > 0 or changed

            for key, roles_for_key in by_key.items():
                keep_id = canonical_ids[key]
                duplicate_ids = [int(role["id"]) for role in roles_for_key if int(role["id"]) != keep_id]
                for duplicate_id in duplicate_ids:
                    conn.execute(text("DELETE FROM roles WHERE id = :id"), {"id": duplicate_id})
                    changed = True

            if inspector.has_table("users"):
                result = conn.execute(
                    text(
                        """
                        UPDATE users
                        SET is_admin = CASE WHEN role_id = :admin_id THEN 1 ELSE 0 END,
                            user_roles = role_id
                        WHERE organization_id = :org_id
                        """
                    ),
                    {"admin_id": canonical_ids["system-admin"], "org_id": org_id},
                )
                changed = (result.rowcount or 0) > 0 or changed

        if conn.dialect.name == "sqlite":
            conn.execute(text("DROP TRIGGER IF EXISTS trg_roles_strict_canonical_insert"))
            conn.execute(
                text(
                    """
                    CREATE TRIGGER trg_roles_strict_canonical_insert
                    BEFORE INSERT ON roles
                    WHEN NEW.slug NOT IN ('system-admin', 'project-manager', 'employee')
                    BEGIN
                        SELECT RAISE(ABORT, 'canonical role slug required');
                    END
                    """
                )
            )
            changed = True
        elif conn.dialect.name == "postgresql":
            conn.execute(
                text(
                    """
                    ALTER TABLE roles
                    DROP CONSTRAINT IF EXISTS ck_roles_canonical_slug
                    """
                )
            )
            conn.execute(
                text(
                    """
                    ALTER TABLE roles
                    ADD CONSTRAINT ck_roles_canonical_slug
                    CHECK (slug IN ('system-admin', 'project-manager', 'employee'))
                    """
                )
            )
            changed = True

    return changed


DEFAULT_COUNTRIES = [
    {"id_code": "AFG", "name": "Afghanistan"},
    {"id_code": "ALB", "name": "Albania"},
    {"id_code": "DZA", "name": "Algeria"},
    {"id_code": "AND", "name": "Andorra"},
    {"id_code": "AGO", "name": "Angola"},
    {"id_code": "ARG", "name": "Argentina"},
    {"id_code": "ARM", "name": "Armenia"},
    {"id_code": "AUS", "name": "Australia"},
    {"id_code": "AUT", "name": "Austria"},
    {"id_code": "AZE", "name": "Azerbaijan"},
    {"id_code": "BHR", "name": "Bahrain"},
    {"id_code": "BGD", "name": "Bangladesh"},
    {"id_code": "BEL", "name": "Belgium"},
    {"id_code": "BRA", "name": "Brazil"},
    {"id_code": "CAN", "name": "Canada"},
    {"id_code": "CHN", "name": "China"},
    {"id_code": "DNK", "name": "Denmark"},
    {"id_code": "EGY", "name": "Egypt"},
    {"id_code": "FIN", "name": "Finland"},
    {"id_code": "FRA", "name": "France"},
    {"id_code": "DEU", "name": "Germany"},
    {"id_code": "GRC", "name": "Greece"},
    {"id_code": "IND", "name": "India"},
    {"id_code": "IDN", "name": "Indonesia"},
    {"id_code": "IRL", "name": "Ireland"},
    {"id_code": "ISR", "name": "Israel"},
    {"id_code": "ITA", "name": "Italy"},
    {"id_code": "JPN", "name": "Japan"},
    {"id_code": "MEX", "name": "Mexico"},
    {"id_code": "NLD", "name": "Netherlands"},
    {"id_code": "NZL", "name": "New Zealand"},
    {"id_code": "NOR", "name": "Norway"},
    {"id_code": "PHL", "name": "Philippines"},
    {"id_code": "POL", "name": "Poland"},
    {"id_code": "PRT", "name": "Portugal"},
    {"id_code": "QAT", "name": "Qatar"},
    {"id_code": "RUS", "name": "Russia"},
    {"id_code": "SAU", "name": "Saudi Arabia"},
    {"id_code": "SGP", "name": "Singapore"},
    {"id_code": "ZAF", "name": "South Africa"},
    {"id_code": "ESP", "name": "Spain"},
    {"id_code": "SWE", "name": "Sweden"},
    {"id_code": "CHE", "name": "Switzerland"},
    {"id_code": "THA", "name": "Thailand"},
    {"id_code": "TUR", "name": "Turkey"},
    {"id_code": "UAE", "name": "United Arab Emirates"},
    {"id_code": "GBR", "name": "United Kingdom"},
    {"id_code": "USA", "name": "United States"},
    {"id_code": "VNM", "name": "Vietnam"},
]


def _slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", (value or "").strip().lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[\s/_|+]+", "-", value, flags=re.UNICODE)
    value = re.sub(r"[^\w-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[-_]+", "-", value, flags=re.UNICODE).strip("-")
    value = re.sub(r"-{2,}", "-", value, flags=re.UNICODE)
    return value[:MAX_SLUG_LENGTH].strip("-")


def _build_slug_candidate(base_slug: str, suffix: int | None = None) -> str:
    if suffix is None:
        return base_slug
    suffix_text = f"-{suffix}"
    head = base_slug[: MAX_SLUG_LENGTH - len(suffix_text)].rstrip("-")
    if not head:
        head = SLUG_FALLBACK[: MAX_SLUG_LENGTH - len(suffix_text)].rstrip("-")
    return f"{head}{suffix_text}"


def ensure_department_categories_slug(engine: Engine) -> bool:
    """Add and backfill department_categories.slug when the database is behind."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("department_categories"):
            return False

        columns = {column["name"] for column in inspector.get_columns("department_categories")}
        if "slug" not in columns:
            conn.execute(text("ALTER TABLE department_categories ADD COLUMN slug VARCHAR(150)"))

        rows = conn.execute(
            text(
                """
                SELECT id, organization_id, name, slug
                FROM department_categories
                ORDER BY organization_id ASC, id ASC
                """
            )
        ).mappings().all()

        grouped_rows: dict[int | None, list] = defaultdict(list)
        for row in rows:
            grouped_rows[row["organization_id"]].append(row)

        updates: list[dict[str, int | str]] = []
        for organization_id in sorted(grouped_rows.keys(), key=lambda value: (value is None, value)):
            used_slugs: set[str] = set()
            for row in grouped_rows[organization_id]:
                base_slug = _slugify(row["name"] or "") or SLUG_FALLBACK
                candidate = _build_slug_candidate(base_slug)
                suffix = 1
                while candidate in used_slugs:
                    candidate = _build_slug_candidate(base_slug, suffix)
                    suffix += 1
                used_slugs.add(candidate)
                if row["slug"] != candidate:
                    updates.append({"id": row["id"], "slug": candidate})

        for update in updates:
            conn.execute(
                text("UPDATE department_categories SET slug = :slug WHERE id = :id"),
                update,
            )

        conn.execute(
            text("CREATE INDEX IF NOT EXISTS ix_department_categories_slug ON department_categories (slug)")
        )
        conn.execute(
            text(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS uq_department_categories_org_slug_active
                ON department_categories (organization_id, slug)
                WHERE is_deleted = 0
                """
            )
        )

        if conn.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE department_categories ALTER COLUMN slug SET NOT NULL"))

        return "slug" not in columns


def _ensure_slug_column(
    engine: Engine,
    table: str,
    scope_col: str,
    slug_fallback: str,
    index_name: str,
) -> bool:
    """Generic helper: add + backfill a slug column on any table that has name + scope_col."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table(table):
            return False

        columns = {c["name"] for c in inspector.get_columns(table)}
        added = False
        if "slug" not in columns:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN slug VARCHAR(150)"))
            added = True

        rows = conn.execute(
            text(f"SELECT id, {scope_col}, name, slug FROM {table} ORDER BY {scope_col} ASC, id ASC")
        ).mappings().all()

        grouped: dict = defaultdict(list)
        for row in rows:
            grouped[row[scope_col]].append(row)

        updates = []
        for scope_val in sorted(grouped.keys(), key=lambda v: (v is None, v)):
            used: set[str] = set()
            for row in grouped[scope_val]:
                base = _slugify(row["name"] or "") or slug_fallback
                candidate = _build_slug_candidate(base)
                suffix = 1
                while candidate in used:
                    candidate = _build_slug_candidate(base, suffix)
                    suffix += 1
                used.add(candidate)
                if row["slug"] != candidate:
                    updates.append({"id": row["id"], "slug": candidate})

        for upd in updates:
            conn.execute(text(f"UPDATE {table} SET slug = :slug WHERE id = :id"), upd)

        conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_slug ON {table} (slug)"))
        conn.execute(
            text(
                f"""
                CREATE UNIQUE INDEX IF NOT EXISTS {index_name}
                ON {table} ({scope_col}, slug)
                WHERE is_deleted = 0
                """
            )
        )

        if conn.dialect.name == "postgresql":
            conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN slug SET NOT NULL"))

        return added


def ensure_roles_slug(engine: Engine) -> bool:
    """Add and backfill roles.slug when the database is behind."""
    return _ensure_slug_column(
        engine,
        table="roles",
        scope_col="organization_id",
        slug_fallback="role",
        index_name="uq_roles_org_slug_active",
    )


def ensure_users_slug(engine: Engine) -> bool:
    """Add and backfill users.slug when the database is behind."""
    return _ensure_slug_column(
        engine,
        table="users",
        scope_col="organization_id",
        slug_fallback="user",
        index_name="uq_users_org_slug_active",
    )


def ensure_roles_accessible_pages(engine: Engine) -> bool:
    """Add roles.accessible_pages when the database is behind the ORM model."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False

        existing = {column["name"] for column in inspector.get_columns("roles")}
        if "accessible_pages" in existing:
            return False

        conn.execute(text("ALTER TABLE roles ADD COLUMN accessible_pages TEXT DEFAULT '[]'"))
        conn.execute(text("UPDATE roles SET accessible_pages = '[]' WHERE accessible_pages IS NULL"))
        return True


def ensure_roles_accessible_pages_text(engine: Engine) -> bool:
    """Widen roles.accessible_pages to TEXT where the backend can alter it."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False

        columns = {column["name"]: column for column in inspector.get_columns("roles")}
        accessible_pages = columns.get("accessible_pages")
        if accessible_pages is None:
            return False

        column_type = str(accessible_pages["type"]).upper()
        if "TEXT" in column_type:
            return False

        if conn.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE roles ALTER COLUMN accessible_pages TYPE TEXT"))
            return True

        # SQLite stores text values without enforcing VARCHAR length, so no
        # physical column rewrite is required for local/test environments.
        return False


def ensure_roles_user_id_column(engine: Engine) -> bool:
    """Add roles.user_id when older databases are missing that compatibility column."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False

        existing = {column["name"] for column in inspector.get_columns("roles")}
        if "user_id" in existing:
            return False

        # Keep this nullable and lightweight so existing databases remain valid.
        # Some deployed environments still expect roles.user_id to exist even
        # though current app code does not rely on it.
        #
        # Prefer the same integer family as users.id when we can discover it;
        # otherwise fall back to the simple INTEGER form requested for manual,
        # migration-free schema updates.
        user_id_type = "INTEGER"
        if inspector.has_table("users"):
            users_columns = {column["name"]: column for column in inspector.get_columns("users")}
            users_id_column = users_columns.get("id")
            if users_id_column is not None:
                discovered_type = str(users_id_column["type"]).upper()
                if "BIGINT" in discovered_type:
                    user_id_type = "BIGINT"

        conn.execute(text(f"ALTER TABLE roles ADD COLUMN user_id {user_id_type}"))
        return True


def ensure_permissions_columns(engine: Engine) -> bool:
    """Add permission columns expected by the ORM and seed data."""
    new_cols = {
        "name": "VARCHAR(150)",
        "display_name": "VARCHAR(200)",
        "description": "TEXT",
        "resource_type": "VARCHAR(100)",
        "action": "VARCHAR(100)",
        "category": "VARCHAR(100)",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("permissions"):
            return False

        existing = {column["name"] for column in inspector.get_columns("permissions")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE permissions ADD COLUMN {col} {col_type}"))
                added.append(col)

        if added:
            conn.execute(
                text(
                    """
                    UPDATE permissions
                    SET name = COALESCE(NULLIF(name, ''), key),
                        display_name = COALESCE(NULLIF(display_name, ''), COALESCE(NULLIF(name, ''), key))
                    """
                )
            )

        return bool(added)


def ensure_rbac_assignment_tables(engine: Engine) -> bool:
    """Create RBAC assignment tables and backfill current user primary roles."""
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles") or not inspector.has_table("users") or not inspector.has_table("permissions"):
            return False

        if not inspector.has_table("role_permissions"):
            if conn.dialect.name == "postgresql":
                conn.execute(text("""
                    CREATE TABLE role_permissions (
                        id BIGSERIAL PRIMARY KEY,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        permission_id BIGINT NOT NULL REFERENCES permissions(id),
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            else:
                conn.execute(text("""
                    CREATE TABLE role_permissions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        permission_id BIGINT NOT NULL REFERENCES permissions(id),
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            changed = True

        if not inspector.has_table("user_role_assignments"):
            if conn.dialect.name == "postgresql":
                conn.execute(text("""
                    CREATE TABLE user_role_assignments (
                        id BIGSERIAL PRIMARY KEY,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        user_id BIGINT NOT NULL REFERENCES users(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        is_primary SMALLINT NOT NULL DEFAULT 0,
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            else:
                conn.execute(text("""
                    CREATE TABLE user_role_assignments (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        user_id BIGINT NOT NULL REFERENCES users(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        is_primary SMALLINT NOT NULL DEFAULT 0,
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            changed = True

        for table in ("role_permissions", "user_role_assignments"):
            existing = {column["name"] for column in inspect(conn).get_columns(table)}
            new_cols = {
                "created_by": "BIGINT",
                "updated_by": "BIGINT",
            }
            for col, col_type in new_cols.items():
                if col not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}"))
                    changed = True

        conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_role_permissions_org_role_permission_active
            ON role_permissions (organization_id, role_id, permission_id)
            WHERE is_deleted = 0
        """))
        conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_user_role_assignments_org_user_role_active
            ON user_role_assignments (organization_id, user_id, role_id)
            WHERE is_deleted = 0
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_user_role_assignments_primary
            ON user_role_assignments (organization_id, user_id, is_primary)
        """))

        result = conn.execute(text("""
            INSERT INTO user_role_assignments (
                organization_id, user_id, role_id, is_primary,
                status, is_deleted, created_at, updated_at
            )
            SELECT u.organization_id, u.id, u.role_id, 1, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            FROM users u
            WHERE u.role_id IS NOT NULL
              AND COALESCE(u.is_deleted, 0) = 0
              AND NOT EXISTS (
                  SELECT 1
                  FROM user_role_assignments ura
                  WHERE ura.organization_id = u.organization_id
                    AND ura.user_id = u.id
                    AND ura.role_id = u.role_id
                    AND COALESCE(ura.is_deleted, 0) = 0
              )
        """))
        changed = changed or result.rowcount > 0

    return changed


def ensure_default_permissions(engine: Engine) -> bool:
    """Seed the stable permission catalog used by DB-backed RBAC."""
    from app.services.permission_catalog import DEFAULT_PERMISSION_CATALOG

    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("permissions"):
            return False

        for permission in DEFAULT_PERMISSION_CATALOG:
            existing = conn.execute(
                text("SELECT id FROM permissions WHERE key = :key AND COALESCE(is_deleted, 0) = 0"),
                {"key": permission["key"]},
            ).first()
            if existing:
                conn.execute(
                    text("""
                        UPDATE permissions
                        SET name = COALESCE(NULLIF(name, ''), :name),
                            display_name = COALESCE(NULLIF(display_name, ''), :display_name),
                            description = COALESCE(NULLIF(description, ''), :description),
                            resource_type = COALESCE(NULLIF(resource_type, ''), :resource_type),
                            action = COALESCE(NULLIF(action, ''), :action),
                            category = COALESCE(NULLIF(category, ''), :category)
                        WHERE key = :key
                    """),
                    permission,
                )
                continue

            conn.execute(
                text("""
                    INSERT INTO permissions (
                        key, name, display_name, description,
                        resource_type, action, category,
                        status, is_deleted, created_at, updated_at
                    )
                    VALUES (
                        :key, :name, :display_name, :description,
                        :resource_type, :action, :category,
                        1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                """),
                permission,
            )
            changed = True

    return changed


def drop_canonical_slug_triggers(engine: Engine) -> bool:
    """Drop the SQLite triggers / PostgreSQL check constraint/triggers that blocked custom roles.

    This is idempotent: safe to call on every startup. Returns True the first
    time it actually removes something, False if nothing was found to drop.
    """
    dropped = False
    with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            try:
                rows = conn.execute(text(
                    "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='roles'"
                )).fetchall()
                for (tg_name,) in rows:
                    if "updated_at" not in tg_name.lower() and "created_at" not in tg_name.lower():
                        conn.execute(text(f"DROP TRIGGER IF EXISTS {tg_name}"))
                        dropped = True
            except Exception:
                pass
        elif engine.dialect.name == "postgresql":
            from sqlalchemy import inspect as _inspect
            try:
                constraints = {
                    item["name"]
                    for item in _inspect(conn).get_check_constraints("roles")
                }
                if "ck_roles_canonical_slug" in constraints:
                    conn.execute(text(
                        "ALTER TABLE roles DROP CONSTRAINT IF EXISTS ck_roles_canonical_slug"
                    ))
                    dropped = True
            except Exception:
                pass

            try:
                # Query tgname from pg_trigger for table 'roles'
                triggers = conn.execute(text(
                    """
                    SELECT tgname 
                    FROM pg_trigger 
                    WHERE tgrelid = 'roles'::regclass 
                      AND NOT tgisinternal
                    """
                )).fetchall()
                for (tg_name,) in triggers:
                    if "updated_at" not in tg_name.lower() and "created_at" not in tg_name.lower():
                        conn.execute(text(f"DROP TRIGGER IF EXISTS {tg_name} ON roles CASCADE"))
                        dropped = True
            except Exception:
                pass
    return dropped


def ensure_role_page_access_table(engine: Engine) -> bool:
    """Create role_page_access and backfill role frontend access from legacy storage."""
    from app.services.permission_catalog import normalize_accessible_pages, resolve_legacy_frontend_access

    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False

        if not inspector.has_table("role_page_access"):
            if conn.dialect.name == "postgresql":
                conn.execute(text("""
                    CREATE TABLE role_page_access (
                        id BIGSERIAL PRIMARY KEY,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        page_key VARCHAR(100) NOT NULL,
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            else:
                conn.execute(text("""
                    CREATE TABLE role_page_access (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP,
                        updated_at TIMESTAMP,
                        deleted_at TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        page_key VARCHAR(100) NOT NULL,
                        created_by BIGINT REFERENCES users(id),
                        updated_by BIGINT REFERENCES users(id)
                    )
                """))
            changed = True

        conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_role_page_access_org_role_page_active
            ON role_page_access (organization_id, role_id, page_key)
            WHERE is_deleted = 0
        """))

        roles = conn.execute(text("""
            SELECT id, organization_id, name, slug, accessible_pages
            FROM roles
            WHERE COALESCE(is_deleted, 0) = 0
            ORDER BY organization_id ASC, id ASC
        """)).mappings().all()

        for role in roles:
            existing_count = conn.execute(
                text("""
                    SELECT COUNT(1)
                    FROM role_page_access
                    WHERE organization_id = :organization_id
                      AND role_id = :role_id
                      AND COALESCE(is_deleted, 0) = 0
                """),
                {"organization_id": role["organization_id"], "role_id": role["id"]},
            ).scalar() or 0
            if existing_count:
                continue

            pages = normalize_accessible_pages(role["accessible_pages"])
            if not pages:
                pages = resolve_legacy_frontend_access(role["name"], role["slug"])

            for page_key in pages:
                conn.execute(
                    text("""
                        INSERT INTO role_page_access (
                            organization_id, role_id, page_key,
                            status, is_deleted, created_at, updated_at
                        )
                        VALUES (
                            :organization_id, :role_id, :page_key,
                            1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                        )
                    """),
                    {
                        "organization_id": role["organization_id"],
                        "role_id": role["id"],
                        "page_key": page_key,
                    },
                )
                changed = True

            if pages:
                conn.execute(
                    text("UPDATE roles SET accessible_pages = :accessible_pages WHERE id = :role_id"),
                    {"accessible_pages": json.dumps(pages), "role_id": role["id"]},
                )

    return changed


def ensure_project_types_slug(engine: Engine) -> bool:
    """Add and backfill project_types.slug when the database is behind."""
    return _ensure_slug_column(
        engine,
        table="project_types",
        scope_col="organization_id",
        slug_fallback="project-type",
        index_name="uq_project_types_org_slug_active",
    )


def ensure_departments_slug(engine: Engine) -> bool:
    """Add and backfill departments.slug when the database is behind."""
    return _ensure_slug_column(
        engine,
        table="departments",
        scope_col="organization_id",
        slug_fallback="department",
        index_name="uq_departments_org_slug_active",
    )


def ensure_departments_tracking_columns(engine: Engine) -> bool:
    """Add missing legacy/compatibility columns to departments."""
    new_cols = {
        "dept_code": "VARCHAR(20)",
        "created_by": "BIGINT",
        "updated_by": "BIGINT",
        "deleted_by": "BIGINT",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("departments"):
            return False

        existing = {column["name"] for column in inspector.get_columns("departments")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE departments ADD COLUMN {col} {col_type}"))
                added.append(col)

        if "description" not in existing:
            conn.execute(text("ALTER TABLE departments ADD COLUMN description TEXT"))
            added.append("description")

        if "dept_code" in existing or "dept_code" in added:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_departments_dept_code ON departments (dept_code)"))
            rows = conn.execute(
                text(
                    """
                    SELECT id
                    FROM departments
                    WHERE is_deleted = 0
                      AND (dept_code IS NULL OR TRIM(dept_code) = '')
                    ORDER BY id DESC
                    """
                )
            ).fetchall()
            for idx, row in enumerate(rows, start=1):
                conn.execute(
                    text("UPDATE departments SET dept_code = :dept_code WHERE id = :department_id"),
                    {"dept_code": f"DEP{idx:03d}", "department_id": row.id},
                )

        return bool(added)


def ensure_department_parent_column(engine: Engine) -> bool:
    """Add parent_department_id to departments for hierarchy support."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("departments"):
            return False
        existing = {column["name"] for column in inspector.get_columns("departments")}
        if "parent_department_id" in existing:
            return False
        try:
            conn.execute(text("ALTER TABLE departments ADD COLUMN parent_department_id BIGINT"))
        except Exception as exc:
            if "duplicate column name" in str(exc).lower():
                return False
            raise
        return True


def ensure_projects_tracking_columns(engine: Engine) -> bool:
    """Add tracking columns (created_by, updated_by) to projects."""
    new_cols = {
        "created_by": "BIGINT",
        "updated_by": "BIGINT",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("projects"):
            return False

        existing = {column["name"] for column in inspector.get_columns("projects")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE projects ADD COLUMN {col} {col_type}"))
                added.append(col)

        return bool(added)


def ensure_audit_tracking_columns(engine: Engine) -> bool:
    """Add audit tracking columns to simple admin CRUD tables."""
    tables = ["department_categories", "project_types", "roles", "task_statuses"]
    new_cols = {
        "created_by": "BIGINT",
        "updated_by": "BIGINT",
    }
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        for table in tables:
            if not inspector.has_table(table):
                continue
            existing = {column["name"] for column in inspector.get_columns(table)}
            for col, col_type in new_cols.items():
                if col not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}"))
                    changed = True
    return changed


def ensure_milestones_slug(engine: Engine) -> bool:
    """Add and backfill milestones.slug when the database is behind (project-scoped)."""
    return _ensure_slug_column(
        engine,
        table="milestones",
        scope_col="project_id",
        slug_fallback="milestone",
        index_name="uq_milestones_project_slug_active",
    )


def ensure_department_categories_active_name_uniqueness(engine: Engine) -> bool:
    """Create a DB-level uniqueness guard for active category names per organization."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("department_categories"):
            return False

        try:
            if conn.dialect.name == "postgresql":
                conn.execute(
                    text(
                        """
                        CREATE UNIQUE INDEX IF NOT EXISTS uq_department_categories_org_name_active
                        ON department_categories (organization_id, lower(btrim(name)))
                        WHERE is_deleted = 0
                        """
                    )
                )
            else:
                conn.execute(
                    text(
                        """
                        CREATE UNIQUE INDEX IF NOT EXISTS uq_department_categories_org_name_active
                        ON department_categories (organization_id, lower(trim(name)))
                        WHERE is_deleted = 0
                        """
                    )
                )
        except SQLAlchemyError:
            return False

        return True


def _ensure_simple_slug_column(engine: Engine, table_name: str, name_col: str = "name", fallback: str = "record") -> bool:
    """Generic helper: add slug column + backfill for any simple (non-scoped) table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table(table_name):
            return False

        columns = {col["name"] for col in inspector.get_columns(table_name)}
        if "slug" not in columns:
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN slug VARCHAR(150)"))

        rows = conn.execute(
            text(f"SELECT id, {name_col} FROM {table_name} WHERE slug IS NULL OR slug = ''")
        ).mappings().all()

        if not rows:
            return False

        for row in rows:
            base = _slugify(row[name_col] or fallback) or fallback
            candidate = base
            suffix = 1
            while True:
                existing = conn.execute(
                    text(f"SELECT id FROM {table_name} WHERE slug = :slug AND id != :id"),
                    {"slug": candidate, "id": row["id"]},
                ).first()
                if not existing:
                    break
                suffix_text = f"-{suffix}"
                candidate = f"{base[:MAX_SLUG_LENGTH - len(suffix_text)]}{suffix_text}"
                suffix += 1
            conn.execute(
                text(f"UPDATE {table_name} SET slug = :slug WHERE id = :id"),
                {"slug": candidate, "id": row["id"]},
            )

        return True


def ensure_holidays_slug(engine: Engine) -> bool:
    return _ensure_simple_slug_column(engine, "holidays", "name", "holiday")


def ensure_sprints_slug(engine: Engine) -> bool:
    changed = _ensure_simple_slug_column(engine, "sprints", "name", "sprint")
    with engine.begin() as conn:
        inspector = inspect(conn)
        if inspector.has_table("sprints"):
            existing = {c["name"] for c in inspector.get_columns("sprints")}
            if "milestone_id" not in existing:
                conn.execute(text("ALTER TABLE sprints ADD COLUMN milestone_id BIGINT REFERENCES milestones(id)"))
                changed = True
    return changed


def ensure_managed_epics_slug(engine: Engine) -> bool:
    changed = _ensure_simple_slug_column(engine, "epics", "name", "epic")
    with engine.begin() as conn:
        inspector = inspect(conn)
        if inspector.has_table("epics"):
            existing = {c["name"] for c in inspector.get_columns("epics")}
            if "sprint_id" not in existing:
                conn.execute(text("ALTER TABLE epics ADD COLUMN sprint_id BIGINT REFERENCES sprints(id)"))
                changed = True
    return changed


def ensure_task_statuses_slug(engine: Engine) -> bool:
    return _ensure_simple_slug_column(engine, "task_statuses", "name", "task-status")


def ensure_default_task_statuses(engine: Engine) -> bool:
    """Seed dynamic task board statuses for every organization if they are missing."""
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("organizations") or not inspector.has_table("task_statuses"):
            return False

        org_rows = conn.execute(text("SELECT id FROM organizations ORDER BY id")).mappings().all()

        for org in org_rows:
            org_id = org["id"]
            first_status_id = None

            for status_def in DEFAULT_TASK_STATUSES:
                existing_id = conn.execute(
                    text(
                        """
                        SELECT id
                        FROM task_statuses
                        WHERE organization_id = :organization_id
                          AND slug = :slug
                          AND COALESCE(is_deleted, 0) = 0
                        LIMIT 1
                        """
                    ),
                    {"organization_id": org_id, "slug": status_def["slug"]},
                ).scalar()

                if existing_id is None:
                    if conn.dialect.name == "postgresql":
                        existing_id = conn.execute(
                            text(
                                """
                                INSERT INTO task_statuses (
                                    organization_id, name, slug, sequence, color,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :organization_id, :name, :slug, :sequence, :color,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                RETURNING id
                                """
                            ),
                            {"organization_id": org_id, **status_def},
                        ).scalar()
                    else:
                        conn.execute(
                            text(
                                """
                                INSERT INTO task_statuses (
                                    organization_id, name, slug, sequence, color,
                                    status, is_deleted, created_at, updated_at
                                )
                                VALUES (
                                    :organization_id, :name, :slug, :sequence, :color,
                                    1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                                )
                                """
                            ),
                            {"organization_id": org_id, **status_def},
                        )
                        existing_id = conn.execute(text("SELECT last_insert_rowid()")).scalar()
                    changed = True
                else:
                    result = conn.execute(
                        text(
                            """
                            UPDATE task_statuses
                            SET sequence = COALESCE(sequence, :sequence),
                                color = COALESCE(color, :color)
                            WHERE id = :id
                              AND (sequence IS NULL OR color IS NULL)
                            """
                        ),
                        {"id": existing_id, "sequence": status_def["sequence"], "color": status_def["color"]},
                    )
                    changed = changed or result.rowcount > 0

                if first_status_id is None and status_def["sequence"] == 1:
                    first_status_id = existing_id

            if first_status_id is not None and inspector.has_table("tasks") and inspector.has_table("projects"):
                result = conn.execute(
                    text(
                        """
                        UPDATE tasks
                        SET status_id = :status_id,
                            updated_at = COALESCE(updated_at, CURRENT_TIMESTAMP)
                        WHERE status_id IS NULL
                          AND COALESCE(is_deleted, 0) = 0
                          AND project_id IN (
                              SELECT id
                              FROM projects
                              WHERE organization_id = :organization_id
                          )
                        """
                    ),
                    {"status_id": first_status_id, "organization_id": org_id},
                )
                changed = changed or result.rowcount > 0

    return changed


def ensure_org_settings_slug(engine: Engine) -> bool:
    return _ensure_simple_slug_column(engine, "settings", "key", "setting")


def ensure_tasks_new_columns(engine: Engine) -> bool:
    """Add newer task columns to the tasks table if missing."""
    new_cols = {
        "sprint_id": "BIGINT",
        "epic_id": "VARCHAR(36)",
        "status_id": "BIGINT",
        "completed_at": "TIMESTAMP",
        "parent_task_id": "BIGINT",
        "created_by": "BIGINT",
        "reporting_to": "BIGINT",
        "assignment_status": "SMALLINT DEFAULT 0",
        "allow_deligate": "SMALLINT NOT NULL DEFAULT 0",
    }
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("tasks"):
            return False
        columns = {c["name"]: c for c in inspector.get_columns("tasks")}
        existing = set(columns.keys())
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE tasks ADD COLUMN {col} {col_type}"))
                changed = True

        if conn.dialect.name == "postgresql" and "epic_id" in columns:
            column_type = str(columns["epic_id"].get("type", "")).upper()
            if "CHAR" not in column_type and "TEXT" not in column_type:
                conn.execute(
                    text("ALTER TABLE tasks ALTER COLUMN epic_id TYPE VARCHAR(36) USING epic_id::text")
                )
                changed = True
    return changed


def ensure_task_time_logs_columns(engine: Engine) -> bool:
    """Add missing columns to the task_time_logs table."""
    new_cols = {
        "description": "TEXT",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("task_time_logs"):
            return False
        existing = {c["name"] for c in inspector.get_columns("task_time_logs")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE task_time_logs ADD COLUMN {col} {col_type}"))
                added.append(col)
    return bool(added)

def ensure_user_profile_columns(engine: Engine) -> bool:
    """Add newer user profile columns to the users table if missing."""
    new_cols = {
        "phone": "VARCHAR(20)",
        "first_name": "VARCHAR(150)",
        "last_name": "VARCHAR(150)",
        "report_to": "BIGINT",
        "avatar_url": "TEXT",
        "user_roles": "BIGINT",
        "bio": "TEXT",
        "employee_id_display": "VARCHAR(50)",
        "city": "VARCHAR(100)",
        "pincode": "VARCHAR(20)",
        "tax_address": "TEXT",
        "emergency_contact_name": "VARCHAR(150)",
        "emergency_contact_no": "VARCHAR(20)",
        "is_sso_user": "SMALLINT NOT NULL DEFAULT 0",
        "token": "TEXT",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        existing = {c["name"] for c in inspector.get_columns("users")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
                added.append(col)
    return bool(added)
    

def enforce_user_not_null_constraints(engine: Engine) -> bool:
    """Enforce NOT NULL constraints on mandatory user profile columns and backfill existing NULLs."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
            
        columns = {c["name"]: c for c in inspector.get_columns("users")}
        
        # 1. Backfill NULL values with sensible defaults
        # First/Last Name from 'name'
        if conn.dialect.name == "sqlite":
            conn.execute(text("""
                UPDATE users
                SET first_name = CASE
                    WHEN instr(trim(COALESCE(name, '')), ' ') > 0
                        THEN substr(trim(name), 1, instr(trim(name), ' ') - 1)
                    WHEN trim(COALESCE(name, '')) <> ''
                        THEN trim(name)
                    ELSE 'Demo'
                END
                WHERE first_name IS NULL OR first_name = ''
            """))
            conn.execute(text("""
                UPDATE users
                SET last_name = CASE
                    WHEN instr(trim(COALESCE(name, '')), ' ') > 0
                        THEN substr(trim(name), instr(trim(name), ' ') + 1)
                    ELSE 'User'
                END
                WHERE last_name IS NULL OR last_name = ''
            """))
        else:
            conn.execute(text("""
                UPDATE users 
                SET first_name = split_part(name, ' ', 1) 
                WHERE first_name IS NULL OR first_name = ''
            """))
            conn.execute(text("""
                UPDATE users 
                SET last_name = CASE 
                    WHEN name LIKE '% %' THEN substring(name from position(' ' in name) + 1) 
                    ELSE 'User' 
                END 
                WHERE last_name IS NULL OR last_name = ''
            """))
        
        # Other simple fields
        conn.execute(text(
            "UPDATE users SET employee_id_display = 'EMP-' || id WHERE employee_id_display IS NULL OR employee_id_display = ''"
        ))
        conn.execute(text(
            "UPDATE users SET designation = 'Employee' WHERE designation IS NULL OR designation = ''"
        ))
        conn.execute(text(
            "UPDATE users SET employment_type = 'Full-Time' WHERE employment_type IS NULL OR employment_type = ''"
        ))
        
        # Foreign Keys (Default to first available if missing, or 1 as fallback)
        conn.execute(text("""
            UPDATE users 
            SET role_id = (SELECT id FROM roles ORDER BY id ASC LIMIT 1) 
            WHERE role_id IS NULL
        """))
        conn.execute(text("""
            UPDATE users 
            SET user_roles = role_id 
            WHERE user_roles IS NULL
        """))
        conn.execute(text("""
            UPDATE users 
            SET department_id = (SELECT id FROM departments ORDER BY id ASC LIMIT 1) 
            WHERE department_id IS NULL
        """))
        
        # 2. Alter columns to NOT NULL (PostgreSQL specific)
        if conn.dialect.name == "postgresql":
            cols_to_not_null = [
                "first_name", "last_name", "employee_id_display", 
                "role_id", "user_roles", "department_id", 
                "designation", "employment_type"
            ]
            for col in cols_to_not_null:
                if col in columns and columns[col]["nullable"]:
                    conn.execute(text(f"ALTER TABLE users ALTER COLUMN {col} SET NOT NULL"))
            
            return True
            
    return False


def _is_bigint_column(column: dict) -> bool:
    column_type = str(column.get("type", "")).upper()
    return "BIGINT" in column_type or "INTEGER" in column_type


def _next_backup_table_name(conn, table_name: str) -> str:
    inspector = inspect(conn)
    base_name = f"{table_name}_legacy"
    candidate = base_name
    suffix = 1
    while inspector.has_table(candidate):
        candidate = f"{base_name}_{suffix}"
        suffix += 1
    return candidate


def ensure_task_comments_spec_schema(engine: Engine) -> bool:
    """Migrate legacy UUID/content task_comments to the provided BIGSERIAL/comment schema."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("task_comments"):
            return False

        columns = {c["name"]: c for c in inspector.get_columns("task_comments")}
        required_columns = {
            "id",
            "task_id",
            "user_id",
            "comment",
            "parent_id",
            "status",
            "is_deleted",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        already_spec = required_columns.issubset(columns) and _is_bigint_column(columns["id"])
        if already_spec:
            return False

        if conn.dialect.name != "postgresql":
            if _is_bigint_column(columns["id"]):
                added = False
                for col, col_type in {
                    "comment": "TEXT",
                    "parent_id": "BIGINT",
                    "status": "SMALLINT DEFAULT 1",
                    "deleted_at": "TIMESTAMP",
                }.items():
                    if col not in columns:
                        conn.execute(text(f"ALTER TABLE task_comments ADD COLUMN {col} {col_type}"))
                        added = True
                if "comment" in columns and "content" in columns:
                    conn.execute(text("UPDATE task_comments SET comment = content WHERE comment IS NULL"))
                return added

            backup = _next_backup_table_name(conn, "task_comments")
            conn.execute(text(f"ALTER TABLE task_comments RENAME TO {backup}"))
            conn.execute(
                text(
                    """
                    CREATE TABLE task_comments (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        task_id BIGINT REFERENCES tasks(id),
                        user_id BIGINT REFERENCES users(id),
                        comment TEXT NOT NULL,
                        parent_id BIGINT,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP NULL DEFAULT NULL,
                        updated_at TIMESTAMP NULL DEFAULT NULL,
                        deleted_at TIMESTAMP NULL DEFAULT NULL
                    )
                    """
                )
            )

            backup_columns = {c["name"] for c in inspect(conn).get_columns(backup)}
            comment_expr = "old.comment" if "comment" in backup_columns else "old.content"
            parent_source = (
                "old.parent_id"
                if "parent_id" in backup_columns
                else "old.parent_comment_id"
            )
            updated_expr = "old.updated_at" if "updated_at" in backup_columns else "old.created_at"
            deleted_expr = "old.deleted_at" if "deleted_at" in backup_columns else "NULL"
            status_expr = "old.status" if "status" in backup_columns else "1"
            is_deleted_expr = (
                "CASE WHEN lower(COALESCE(CAST(old.is_deleted AS TEXT), '0')) IN ('true', 't', '1') THEN 1 ELSE 0 END"
                if "is_deleted" in backup_columns
                else "0"
            )

            conn.execute(
                text(
                    f"""
                    CREATE TEMP TABLE task_comments_id_map AS
                    SELECT
                        old.id AS old_id,
                        ROW_NUMBER() OVER (ORDER BY old.created_at, old.id) AS new_id
                    FROM {backup} old
                    """
                )
            )
            conn.execute(
                text(
                    f"""
                    INSERT INTO task_comments (
                        id, task_id, user_id, comment, parent_id, status, is_deleted,
                        created_at, updated_at, deleted_at
                    )
                    SELECT
                        mapped.new_id,
                        old.task_id,
                        old.user_id,
                        COALESCE({comment_expr}, ''),
                        parent_map.new_id,
                        COALESCE({status_expr}, 1),
                        {is_deleted_expr},
                        old.created_at,
                        {updated_expr},
                        {deleted_expr}
                    FROM {backup} old
                    JOIN task_comments_id_map mapped ON old.id = mapped.old_id
                    LEFT JOIN task_comments_id_map parent_map ON {parent_source} = parent_map.old_id
                    ORDER BY mapped.new_id
                    """
                )
            )

            reaction_inspector = inspect(conn)
            if reaction_inspector.has_table("comment_reactions"):
                reaction_columns = {
                    c["name"]: c for c in reaction_inspector.get_columns("comment_reactions")
                }
                if not _is_bigint_column(reaction_columns.get("comment_id", {})):
                    reaction_backup = _next_backup_table_name(conn, "comment_reactions")
                    conn.execute(text(f"ALTER TABLE comment_reactions RENAME TO {reaction_backup}"))
                    conn.execute(
                        text(
                            """
                            CREATE TABLE comment_reactions (
                                id VARCHAR(36) PRIMARY KEY,
                                comment_id BIGINT REFERENCES task_comments(id),
                                user_id BIGINT REFERENCES users(id),
                                reaction VARCHAR(50) NOT NULL,
                                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                            )
                            """
                        )
                    )
                    reaction_backup_columns = {
                        c["name"] for c in inspect(conn).get_columns(reaction_backup)
                    }
                    if {"id", "comment_id", "user_id", "reaction"}.issubset(reaction_backup_columns):
                        created_expr = (
                            "old.created_at"
                            if "created_at" in reaction_backup_columns
                            else "CURRENT_TIMESTAMP"
                        )
                        conn.execute(
                            text(
                                f"""
                                INSERT INTO comment_reactions (id, comment_id, user_id, reaction, created_at)
                                SELECT old.id, mapped.new_id, old.user_id, old.reaction, {created_expr}
                                FROM {reaction_backup} old
                                JOIN task_comments_id_map mapped ON old.comment_id = mapped.old_id
                                """
                            )
                        )

            conn.execute(text("DROP TABLE task_comments_id_map"))
            return True

        backup = _next_backup_table_name(conn, "task_comments")
        conn.execute(text(f"ALTER TABLE task_comments RENAME TO {backup}"))
        conn.execute(
            text(
                """
                CREATE TABLE task_comments (
                    id BIGSERIAL,
                    task_id BIGINT REFERENCES tasks(id),
                    user_id BIGINT REFERENCES users(id),
                    comment TEXT NOT NULL,
                    parent_id BIGINT,
                    status SMALLINT DEFAULT 1,
                    is_deleted SMALLINT DEFAULT 0,
                    created_at TIMESTAMP NULL DEFAULT NULL,
                    updated_at TIMESTAMP NULL DEFAULT NULL,
                    deleted_at TIMESTAMP NULL DEFAULT NULL,
                    CONSTRAINT task_comments_spec_pkey PRIMARY KEY (id)
                )
                """
            )
        )

        backup_columns = {c["name"] for c in inspect(conn).get_columns(backup)}
        comment_expr = "old.comment" if "comment" in backup_columns else "old.content"
        parent_join = (
            "LEFT JOIN mapped pm ON old.parent_comment_id = pm.old_id"
            if "parent_comment_id" in backup_columns
            else "LEFT JOIN mapped pm ON false"
        )
        updated_expr = "old.updated_at" if "updated_at" in backup_columns else "NULL::timestamp"
        deleted_expr = "old.deleted_at" if "deleted_at" in backup_columns else "NULL::timestamp"
        status_expr = "old.status" if "status" in backup_columns else "1"
        is_deleted_expr = (
            "CASE WHEN old.is_deleted::text IN ('true', 't', '1') THEN 1 ELSE 0 END"
            if "is_deleted" in backup_columns
            else "0"
        )

        conn.execute(
            text(
                f"""
                WITH mapped AS (
                    SELECT
                        old.id AS old_id,
                        row_number() OVER (ORDER BY old.created_at NULLS FIRST, old.id)::bigint AS new_id
                    FROM {backup} old
                )
                INSERT INTO task_comments (
                    id, task_id, user_id, comment, parent_id, status, is_deleted,
                    created_at, updated_at, deleted_at
                )
                SELECT
                    mapped.new_id,
                    old.task_id,
                    old.user_id,
                    COALESCE({comment_expr}, ''),
                    pm.new_id,
                    COALESCE({status_expr}, 1)::smallint,
                    {is_deleted_expr},
                    old.created_at,
                    {updated_expr},
                    {deleted_expr}
                FROM {backup} old
                JOIN mapped ON old.id = mapped.old_id
                {parent_join}
                ORDER BY mapped.new_id
                """
            )
        )
        conn.execute(
            text(
                """
                SELECT setval(
                    pg_get_serial_sequence('task_comments', 'id'),
                    COALESCE((SELECT MAX(id) FROM task_comments), 1),
                    (SELECT COUNT(*) > 0 FROM task_comments)
                )
                """
            )
        )
        return True


def ensure_task_attachments_spec_schema(engine: Engine) -> bool:
    """Migrate legacy UUID/filename task_attachments to the provided BIGSERIAL/file_name schema."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("task_attachments"):
            return False

        columns = {c["name"]: c for c in inspector.get_columns("task_attachments")}
        required_columns = {
            "id",
            "task_id",
            "uploaded_by",
            "file_name",
            "file_path",
            "file_type",
            "file_size",
            "status",
            "is_deleted",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        already_spec = required_columns.issubset(columns) and _is_bigint_column(columns["id"])
        if already_spec:
            return False

        if conn.dialect.name != "postgresql":
            if _is_bigint_column(columns["id"]):
                added = False
                for col, col_type in {
                    "uploaded_by": "BIGINT",
                    "file_name": "VARCHAR(255)",
                    "file_type": "VARCHAR(100)",
                    "status": "SMALLINT DEFAULT 1",
                    "updated_at": "TIMESTAMP",
                    "deleted_at": "TIMESTAMP",
                }.items():
                    if col not in columns:
                        conn.execute(text(f"ALTER TABLE task_attachments ADD COLUMN {col} {col_type}"))
                        added = True
                return added

            backup = _next_backup_table_name(conn, "task_attachments")
            conn.execute(text(f"ALTER TABLE task_attachments RENAME TO {backup}"))
            conn.execute(
                text(
                    """
                    CREATE TABLE task_attachments (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        task_id BIGINT REFERENCES tasks(id),
                        uploaded_by BIGINT REFERENCES users(id),
                        file_name VARCHAR(255),
                        file_path TEXT,
                        file_type VARCHAR(100),
                        file_size BIGINT,
                        status SMALLINT DEFAULT 1,
                        is_deleted SMALLINT DEFAULT 0,
                        created_at TIMESTAMP NULL DEFAULT NULL,
                        updated_at TIMESTAMP NULL DEFAULT NULL,
                        deleted_at TIMESTAMP NULL DEFAULT NULL
                    )
                    """
                )
            )

            backup_columns = {c["name"] for c in inspect(conn).get_columns(backup)}
            uploaded_by_expr = "old.uploaded_by" if "uploaded_by" in backup_columns else "old.user_id"
            file_name_expr = "old.file_name" if "file_name" in backup_columns else "old.filename"
            file_type_expr = "old.file_type" if "file_type" in backup_columns else "old.mime_type"
            updated_expr = "old.updated_at" if "updated_at" in backup_columns else "old.created_at"
            deleted_expr = "old.deleted_at" if "deleted_at" in backup_columns else "NULL"
            status_expr = "old.status" if "status" in backup_columns else "1"
            is_deleted_expr = (
                "CASE WHEN lower(COALESCE(CAST(old.is_deleted AS TEXT), '0')) IN ('true', 't', '1') THEN 1 ELSE 0 END"
                if "is_deleted" in backup_columns
                else "0"
            )

            conn.execute(
                text(
                    f"""
                    CREATE TEMP TABLE task_attachments_id_map AS
                    SELECT
                        old.id AS old_id,
                        ROW_NUMBER() OVER (ORDER BY old.created_at, old.id) AS new_id
                    FROM {backup} old
                    """
                )
            )
            conn.execute(
                text(
                    f"""
                    INSERT INTO task_attachments (
                        id, task_id, uploaded_by, file_name, file_path, file_type,
                        file_size, status, is_deleted, created_at, updated_at, deleted_at
                    )
                    SELECT
                        mapped.new_id,
                        old.task_id,
                        {uploaded_by_expr},
                        {file_name_expr},
                        old.file_path,
                        {file_type_expr},
                        CAST(old.file_size AS INTEGER),
                        COALESCE({status_expr}, 1),
                        {is_deleted_expr},
                        old.created_at,
                        {updated_expr},
                        {deleted_expr}
                    FROM {backup} old
                    JOIN task_attachments_id_map mapped ON old.id = mapped.old_id
                    ORDER BY mapped.new_id
                    """
                )
            )
            conn.execute(text("DROP TABLE task_attachments_id_map"))
            return True

        backup = _next_backup_table_name(conn, "task_attachments")
        conn.execute(text(f"ALTER TABLE task_attachments RENAME TO {backup}"))
        conn.execute(
            text(
                """
                CREATE TABLE task_attachments (
                    id BIGSERIAL,
                    task_id BIGINT REFERENCES tasks(id),
                    uploaded_by BIGINT REFERENCES users(id),
                    file_name VARCHAR(255),
                    file_path TEXT,
                    file_type VARCHAR(100),
                    file_size BIGINT,
                    status SMALLINT DEFAULT 1,
                    is_deleted SMALLINT DEFAULT 0,
                    created_at TIMESTAMP NULL DEFAULT NULL,
                    updated_at TIMESTAMP NULL DEFAULT NULL,
                    deleted_at TIMESTAMP NULL DEFAULT NULL,
                    CONSTRAINT task_attachments_spec_pkey PRIMARY KEY (id)
                )
                """
            )
        )

        backup_columns = {c["name"] for c in inspect(conn).get_columns(backup)}
        uploaded_by_expr = "old.uploaded_by" if "uploaded_by" in backup_columns else "old.user_id"
        file_name_expr = "old.file_name" if "file_name" in backup_columns else "old.filename"
        file_type_expr = "old.file_type" if "file_type" in backup_columns else "old.mime_type"
        updated_expr = "old.updated_at" if "updated_at" in backup_columns else "NULL::timestamp"
        deleted_expr = "old.deleted_at" if "deleted_at" in backup_columns else "NULL::timestamp"
        status_expr = "old.status" if "status" in backup_columns else "1"
        is_deleted_expr = (
            "CASE WHEN old.is_deleted::text IN ('true', 't', '1') THEN 1 ELSE 0 END"
            if "is_deleted" in backup_columns
            else "0"
        )

        conn.execute(
            text(
                f"""
                WITH mapped AS (
                    SELECT
                        old.id AS old_id,
                        row_number() OVER (ORDER BY old.created_at NULLS FIRST, old.id)::bigint AS new_id
                    FROM {backup} old
                )
                INSERT INTO task_attachments (
                    id, task_id, uploaded_by, file_name, file_path, file_type,
                    file_size, status, is_deleted, created_at, updated_at, deleted_at
                )
                SELECT
                    mapped.new_id,
                    old.task_id,
                    {uploaded_by_expr},
                    {file_name_expr},
                    old.file_path,
                    {file_type_expr},
                    old.file_size::bigint,
                    COALESCE({status_expr}, 1)::smallint,
                    {is_deleted_expr},
                    old.created_at,
                    {updated_expr},
                    {deleted_expr}
                FROM {backup} old
                JOIN mapped ON old.id = mapped.old_id
                ORDER BY mapped.new_id
                """
            )
        )
        conn.execute(
            text(
                """
                SELECT setval(
                    pg_get_serial_sequence('task_attachments', 'id'),
                    COALESCE((SELECT MAX(id) FROM task_attachments), 1),
                    (SELECT COUNT(*) > 0 FROM task_attachments)
                )
                """
            )
        )
        return True


def ensure_user_tracking_columns(engine: Engine) -> bool:
    """Add audit tracking columns to the users table."""
    new_cols = {
        "created_by": "BIGINT",
        "updated_by": "BIGINT",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        existing = {column["name"] for column in inspector.get_columns("users")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
                added.append(col)
    return bool(added)


def ensure_comment_reactions_spec_schema(engine: Engine) -> bool:
    """Ensure comment_reactions points at the current BIGINT task_comments table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("comment_reactions"):
            if conn.dialect.name == "postgresql":
                conn.execute(
                    text(
                        """
                        CREATE TABLE comment_reactions (
                            id VARCHAR(36) PRIMARY KEY,
                            comment_id BIGINT REFERENCES task_comments(id),
                            user_id BIGINT REFERENCES users(id),
                            reaction VARCHAR(50) NOT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
                return True
            return False

        columns = {c["name"]: c for c in inspector.get_columns("comment_reactions")}
        fks = inspector.get_foreign_keys("comment_reactions")
        comment_fk = next((fk for fk in fks if "comment_id" in fk.get("constrained_columns", [])), None)
        already_spec = (
            "comment_id" in columns
            and _is_bigint_column(columns["comment_id"])
            and comment_fk is not None
            and comment_fk.get("referred_table") == "task_comments"
        )
        if already_spec:
            return False

        if conn.dialect.name != "postgresql":
            return False

        backup = _next_backup_table_name(conn, "comment_reactions")
        conn.execute(text(f"ALTER TABLE comment_reactions RENAME TO {backup}"))
        conn.execute(
            text(
                """
                CREATE TABLE comment_reactions (
                    id VARCHAR(36) PRIMARY KEY,
                    comment_id BIGINT REFERENCES task_comments(id),
                    user_id BIGINT REFERENCES users(id),
                    reaction VARCHAR(50) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )

        backup_columns = {c["name"] for c in inspect(conn).get_columns(backup)}
        if {"id", "comment_id", "user_id", "reaction"}.issubset(backup_columns):
            created_expr = "old.created_at" if "created_at" in backup_columns else "CURRENT_TIMESTAMP"
            conn.execute(
                text(
                    f"""
                    INSERT INTO comment_reactions (id, comment_id, user_id, reaction, created_at)
                    SELECT old.id, old.comment_id::bigint, old.user_id, old.reaction, {created_expr}
                    FROM {backup} old
                    WHERE old.comment_id ~ '^[0-9]+$'
                      AND EXISTS (
                          SELECT 1
                          FROM task_comments c
                          WHERE c.id = old.comment_id::bigint
                      )
                    """
                )
            )
        return True


def ensure_countries_table(engine: Engine) -> bool:
    """Ensure the countries table exists and is populated."""
    with engine.begin() as conn:
        # 1. Ensure table exists
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS countries (
                id BIGSERIAL PRIMARY KEY,
                id_code VARCHAR(3) UNIQUE NOT NULL,
                name VARCHAR(100) NOT NULL,
                status SMALLINT DEFAULT 1,
                is_deleted SMALLINT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP,
                deleted_at TIMESTAMP
            )
        """))
        
        # 2. Ensure it has data
        res = conn.execute(text("SELECT count(*) FROM countries")).scalar()
        if res == 0:
            print(f"[Repair] Countries table empty, seeding {len(DEFAULT_COUNTRIES)} defaults...")
            for country in DEFAULT_COUNTRIES:
                conn.execute(
                    text("INSERT INTO countries (id_code, name) VALUES (:id_code, :name)"),
                    country
                )
            return True
    return False


def ensure_clients_new_columns(engine: Engine) -> bool:
    """Add client_id and country_id to clients table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("clients"):
            return False

        columns = {c["name"]: c for c in inspector.get_columns("clients")}
        changed = False

        if "client_id" not in columns:
            conn.execute(text("ALTER TABLE clients ADD COLUMN client_id VARCHAR(50)"))
            conn.execute(text("UPDATE clients SET client_id = 'CLT-' || id WHERE client_id IS NULL"))
            if conn.dialect.name == "postgresql":
                conn.execute(text("ALTER TABLE clients ALTER COLUMN client_id SET NOT NULL"))
            changed = True

        if "country_id" not in columns:
            conn.execute(text("ALTER TABLE clients ADD COLUMN country_id BIGINT REFERENCES countries(id)"))
            changed = True

        if "country" in columns and "country_name" not in columns:
            conn.execute(text("ALTER TABLE clients RENAME COLUMN country TO country_name"))
            changed = True
        elif "country_name" not in columns:
            conn.execute(text("ALTER TABLE clients ADD COLUMN country_name VARCHAR(100)"))
            changed = True

        if "short_name" not in columns:
            conn.execute(text("ALTER TABLE clients ADD COLUMN short_name VARCHAR(100)"))
            changed = True

        if "description" not in columns:
            conn.execute(text("ALTER TABLE clients ADD COLUMN description TEXT"))
            changed = True

        tracking_cols = {
            "created_by": "BIGINT",
            "updated_by": "BIGINT",
        }
        for col, col_type in tracking_cols.items():
            if col not in columns:
                conn.execute(text(f"ALTER TABLE clients ADD COLUMN {col} {col_type}"))
                changed = True

        if conn.dialect.name == "postgresql":
            existing_constraints = [c["name"] for c in inspector.get_unique_constraints("clients")]
            if "uq_clients_client_id" not in existing_constraints:
                conn.execute(text("ALTER TABLE clients ADD CONSTRAINT uq_clients_client_id UNIQUE (client_id)"))
                changed = True

        return changed


def ensure_projects_country_code(engine: Engine) -> bool:
    """Add country_code to projects table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("projects"):
            return False
        columns = {c["name"] for c in inspector.get_columns("projects")}
        if "country_code" not in columns:
            conn.execute(text("ALTER TABLE projects ADD COLUMN country_code VARCHAR(10)"))
            return True
        return False


def ensure_projects_short_name(engine: Engine) -> bool:
    """Add short_name to projects table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("projects"):
            return False
        columns = {c["name"] for c in inspector.get_columns("projects")}
        if "short_name" not in columns:
            conn.execute(text("ALTER TABLE projects ADD COLUMN short_name VARCHAR(50)"))
            return True
        return False


def ensure_project_reporting_columns(engine: Engine) -> bool:
    """Add reporting_to columns for project memberships and invites."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        changed = False

        if inspector.has_table("project_users"):
            project_user_columns = {c["name"] for c in inspector.get_columns("project_users")}
            if "reporting_to" not in project_user_columns:
                conn.execute(text("ALTER TABLE project_users ADD COLUMN reporting_to BIGINT REFERENCES users(id)"))
                changed = True
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_project_users_reporting_to ON project_users (reporting_to)"))

        if inspector.has_table("project_invites"):
            project_invite_columns = {c["name"] for c in inspector.get_columns("project_invites")}
            if "reporting_to" not in project_invite_columns:
                conn.execute(text("ALTER TABLE project_invites ADD COLUMN reporting_to BIGINT REFERENCES users(id)"))
                changed = True
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_project_invites_reporting_to ON project_invites (reporting_to)"))

        return changed


def ensure_users_new_columns(engine: Engine) -> bool:
    """Add middle_name, cost, country_code to users table."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        columns = {c["name"] for c in inspector.get_columns("users")}
        changed = False
        if "middle_name" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN middle_name VARCHAR(150)"))
            changed = True
        if "cost" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN cost NUMERIC(10, 2)"))
            changed = True
        if "country_code" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN country_code VARCHAR(10)"))
            changed = True
        return changed


def ensure_projects_mandatory_columns(engine: Engine) -> bool:
    """Make project core columns mandatory."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("projects"):
            return False
        
        columns = {c["name"]: c for c in inspector.get_columns("projects")}
        changed = False
        
        if conn.dialect.name == "postgresql":
            # Fill code nulls
            conn.execute(text("UPDATE projects SET code = 'PRJ-' || id WHERE code IS NULL"))
            
            for col in ["code", "client_id", "project_type_id"]:
                if col in columns and columns[col]["nullable"]:
                    # Check if there are nulls. If so, try to find a valid default or fail gracefully.
                    null_count = conn.execute(text(f"SELECT COUNT(*) FROM projects WHERE {col} IS NULL")).scalar()
                    if null_count > 0 and col != "code":
                        table_map = {"client_id": "clients", "project_type_id": "project_types"}
                        default_id = conn.execute(text(f"SELECT id FROM {table_map[col]} LIMIT 1")).scalar()
                        if default_id:
                            conn.execute(text(f"UPDATE projects SET {col} = :def WHERE {col} IS NULL"), {"def": default_id})
                    
                    # Check again - if no nulls remain, set NOT NULL
                    final_nulls = conn.execute(text(f"SELECT COUNT(*) FROM projects WHERE {col} IS NULL")).scalar()
                    if final_nulls == 0:
                        conn.execute(text(f"ALTER TABLE projects ALTER COLUMN {col} SET NOT NULL"))
                        changed = True
        return changed


def ensure_project_invites_table(engine: Engine) -> bool:
    """Create project_invites when the database predates the invitation flow."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if inspector.has_table("project_invites"):
            return False

        if conn.dialect.name == "sqlite":
            conn.execute(
                text(
                    """
                    CREATE TABLE project_invites (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        project_id BIGINT NOT NULL REFERENCES projects(id),
                        email VARCHAR(255) NOT NULL,
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        reporting_to BIGINT NULL REFERENCES users(id),
                        invitation_code VARCHAR(64) NOT NULL UNIQUE,
                        invite_date TIMESTAMP NOT NULL,
                        expire_date TIMESTAMP NOT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        invited_by BIGINT NULL REFERENCES users(id),
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL
                    )
                    """
                )
            )
        else:
            conn.execute(
                text(
                    """
                    CREATE TABLE project_invites (
                        id BIGSERIAL PRIMARY KEY,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        project_id BIGINT NOT NULL REFERENCES projects(id),
                        email VARCHAR(255) NOT NULL,
                        role_id BIGINT NOT NULL REFERENCES roles(id),
                        reporting_to BIGINT NULL REFERENCES users(id),
                        invitation_code VARCHAR(64) NOT NULL UNIQUE,
                        invite_date TIMESTAMP NOT NULL,
                        expire_date TIMESTAMP NOT NULL,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        invited_by BIGINT NULL REFERENCES users(id),
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL
                    )
                    """
                )
            )

        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_project_invites_email ON project_invites (email)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_project_invites_reporting_to ON project_invites (reporting_to)"))
        conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS ix_project_invites_org_project_status
                ON project_invites (organization_id, project_id, status)
                """
            )
        )
        return True


def ensure_user_admin_column(engine: Engine) -> bool:
    """Add is_admin column to users table if missing."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        existing = {c["name"] for c in inspector.get_columns("users")}
        if "is_admin" not in existing:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_admin SMALLINT NOT NULL DEFAULT 0"))
            return True
    return False


def ensure_user_admin_flags(engine: Engine) -> bool:
    """Align users.is_admin with the user's current admin role."""
    admin_roles = ("admin", "org_admin", "system_admin", "organization admin")
    role_literals = ", ".join(f"'{role}'" for role in admin_roles)

    mismatch_sql = text(
        f"""
        SELECT COUNT(*)
        FROM users u
        LEFT JOIN roles r ON r.id = COALESCE(u.role_id, u.user_roles)
        WHERE COALESCE(u.is_deleted, 0) = 0
          AND COALESCE(u.is_admin, 0) != CASE
                WHEN LOWER(TRIM(COALESCE(r.name, ''))) IN ({role_literals}) THEN 1
                ELSE 0
              END
        """
    )
    repair_sql = text(
        f"""
        UPDATE users
        SET is_admin = CASE
            WHEN EXISTS (
                SELECT 1
                FROM roles r
                WHERE r.id = COALESCE(users.role_id, users.user_roles)
                  AND LOWER(TRIM(COALESCE(r.name, ''))) IN ({role_literals})
            ) THEN 1
            ELSE 0
        END
        WHERE COALESCE(is_deleted, 0) = 0
        """
    )

    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users") or not inspector.has_table("roles"):
            return False

        mismatch_count = conn.execute(mismatch_sql).scalar() or 0
        if int(mismatch_count) == 0:
            return False

        conn.execute(repair_sql)
        return True


def ensure_task_assignment_logs_table(engine: Engine) -> bool:
    """Create task_assignment_logs when the database is behind the models."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if inspector.has_table("task_assignment_logs"):
            return False

        id_type = "INTEGER PRIMARY KEY AUTOINCREMENT" if conn.dialect.name == "sqlite" else "BIGSERIAL PRIMARY KEY"
        conn.execute(
            text(
                f"""
                CREATE TABLE task_assignment_logs (
                    id {id_type},
                    organization_id BIGINT REFERENCES organizations(id),
                    task_id BIGINT REFERENCES tasks(id),
                    from_user_id BIGINT REFERENCES users(id),
                    to_user_id BIGINT REFERENCES users(id),
                    action SMALLINT,
                    remarks TEXT,
                    created_at TIMESTAMP NULL DEFAULT NULL
                )
                """
            )
        )
        return True


def ensure_notifications_assignment_columns(engine: Engine) -> bool:
    """Add notification columns used by entity-aware task assignment events."""
    new_cols = {
        "organization_id": "BIGINT",
        "entity_type": "VARCHAR(50)",
        "entity_id": "BIGINT",
        "updated_at": "TIMESTAMP",
        "deleted_at": "TIMESTAMP",
    }
    added: list[str] = []
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("notifications"):
            return False
        existing = {c["name"] for c in inspector.get_columns("notifications")}
        for col, col_type in new_cols.items():
            if col not in existing:
                conn.execute(text(f"ALTER TABLE notifications ADD COLUMN {col} {col_type}"))
                added.append(col)
        if conn.dialect.name == "postgresql" and "organization_id" not in existing:
            conn.execute(
                text(
                    """
                    UPDATE notifications n
                    SET organization_id = u.organization_id
                    FROM users u
                    WHERE n.user_id = u.id
                      AND n.organization_id IS NULL
                    """
                )
            )
    return bool(added)


def ensure_timesheet_workflow_schema(engine: Engine) -> bool:
    """Add weekly-timesheet workflow columns and approval history table."""
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)

        if inspector.has_table("timesheets"):
            timesheet_columns = {c["name"] for c in inspector.get_columns("timesheets")}
            desired_timesheet_columns = {
                "updated_at": "TIMESTAMP",
                "denied_at": "TIMESTAMP",
                "returned_at": "TIMESTAMP",
                "last_resubmitted_at": "TIMESTAMP",
                "approval_owner_project_id": "BIGINT",
                "approval_owner_user_id": "BIGINT",
                "decision_comment": "TEXT",
            }
            for column_name, column_type in desired_timesheet_columns.items():
                if column_name not in timesheet_columns:
                    conn.execute(text(f"ALTER TABLE timesheets ADD COLUMN {column_name} {column_type}"))
                    changed = True

        if inspector.has_table("time_entries"):
            time_entry_columns = {c["name"] for c in inspector.get_columns("time_entries")}
            desired_time_entry_columns = {
                "task_name": "VARCHAR(255)",
                "milestone_id": "BIGINT",
                "sprint_id": "BIGINT",
                "epic_id": "VARCHAR(36)",
                "expenditure_type": "VARCHAR(120)",
                "line_key": "VARCHAR(64)",
                "line_order": "INTEGER NOT NULL DEFAULT 0",
            }
            for column_name, column_type in desired_time_entry_columns.items():
                if column_name not in time_entry_columns:
                    conn.execute(text(f"ALTER TABLE time_entries ADD COLUMN {column_name} {column_type}"))
                    changed = True

            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_time_entries_line_key ON time_entries (line_key)"))

        if not inspector.has_table("timesheet_approvals"):
            if conn.dialect.name == "sqlite":
                conn.execute(
                    text(
                        """
                        CREATE TABLE timesheet_approvals (
                            id VARCHAR(36) PRIMARY KEY,
                            timesheet_id VARCHAR(36) NOT NULL REFERENCES timesheets(id),
                            approver_user_id BIGINT NULL REFERENCES users(id),
                            actor_user_id BIGINT NULL REFERENCES users(id),
                            decision VARCHAR(30) NOT NULL,
                            comment TEXT NULL,
                            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            acted_at TIMESTAMP NULL
                        )
                        """
                    )
                )
            else:
                conn.execute(
                    text(
                        """
                        CREATE TABLE timesheet_approvals (
                            id VARCHAR(36) PRIMARY KEY,
                            timesheet_id VARCHAR(36) NOT NULL REFERENCES timesheets(id),
                            approver_user_id BIGINT NULL REFERENCES users(id),
                            actor_user_id BIGINT NULL REFERENCES users(id),
                            decision VARCHAR(30) NOT NULL,
                            comment TEXT NULL,
                            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                            acted_at TIMESTAMP NULL
                        )
                        """
                    )
                )
            changed = True

        # Some upgraded databases already have these tables from an earlier
        # workflow version. Repair their columns as well as creating them for
        # fresh installs; otherwise eager-loading the relationships makes the
        # approvals queue fail before it can serialize a single timesheet.
        inspector = inspect(conn)
        if inspector.has_table("timesheet_approvals"):
            approval_columns = {c["name"] for c in inspector.get_columns("timesheet_approvals")}
            desired_approval_columns = {
                "approver_user_id": "BIGINT",
                "actor_user_id": "BIGINT",
                "decision": "VARCHAR(30)",
                "comment": "TEXT",
                "created_at": "TIMESTAMP",
                "acted_at": "TIMESTAMP",
            }
            for column_name, column_type in desired_approval_columns.items():
                if column_name not in approval_columns:
                    conn.execute(text(f"ALTER TABLE timesheet_approvals ADD COLUMN {column_name} {column_type}"))
                    changed = True
            conn.execute(text("UPDATE timesheet_approvals SET decision = 'pending' WHERE decision IS NULL"))
            conn.execute(
                text(
                    """
                    CREATE INDEX IF NOT EXISTS ix_timesheet_approvals_timesheet
                    ON timesheet_approvals (timesheet_id)
                    """
                )
            )

        if not inspector.has_table("timesheet_row_approvals"):
            conn.execute(
                text(
                    """
                    CREATE TABLE timesheet_row_approvals (
                        id VARCHAR(36) PRIMARY KEY,
                        timesheet_id VARCHAR(36) NOT NULL REFERENCES timesheets(id),
                        line_key VARCHAR(64) NOT NULL,
                        approver_user_id BIGINT NULL REFERENCES users(id),
                        actor_user_id BIGINT NULL REFERENCES users(id),
                        decision VARCHAR(30) NOT NULL,
                        comment TEXT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        acted_at TIMESTAMP NULL
                    )
                    """
                )
            )
            changed = True

        inspector = inspect(conn)
        if inspector.has_table("timesheet_row_approvals"):
            row_approval_columns = {c["name"] for c in inspector.get_columns("timesheet_row_approvals")}
            desired_row_approval_columns = {
                "line_key": "VARCHAR(64)",
                "approver_user_id": "BIGINT",
                "actor_user_id": "BIGINT",
                "decision": "VARCHAR(30)",
                "comment": "TEXT",
                "created_at": "TIMESTAMP",
                "acted_at": "TIMESTAMP",
            }
            for column_name, column_type in desired_row_approval_columns.items():
                if column_name not in row_approval_columns:
                    conn.execute(text(f"ALTER TABLE timesheet_row_approvals ADD COLUMN {column_name} {column_type}"))
                    changed = True
            conn.execute(text("UPDATE timesheet_row_approvals SET decision = 'pending' WHERE decision IS NULL"))
            conn.execute(
                text(
                    """
                    CREATE INDEX IF NOT EXISTS ix_timesheet_row_approvals_timesheet
                    ON timesheet_row_approvals (timesheet_id)
                    """
                )
            )
            conn.execute(
                text(
                    """
                    CREATE INDEX IF NOT EXISTS ix_timesheet_row_approvals_line_key
                    ON timesheet_row_approvals (line_key)
                    """
                )
            )

    return changed


def ensure_user_force_password_reset_column(engine: Engine) -> bool:
    """Add force_password_reset column to users table if missing."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        existing = {c["name"] for c in inspector.get_columns("users")}
        if "force_password_reset" in existing:
            return False
        conn.execute(text("ALTER TABLE users ADD COLUMN force_password_reset SMALLINT NOT NULL DEFAULT 0"))
        return True


def ensure_users_email_partial_index(engine: Engine) -> bool:
    """Replace global unique constraint on users.email with a partial unique index
    covering only active (non-deleted) users. This allows the same email to be
    re-registered after a soft-delete.
    """
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False

        # Check if partial index already exists
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("users")}
        if "uq_users_email_active" in existing_indexes:
            return False

        dialect = conn.dialect.name

        if dialect == "postgresql":
            # Drop the old global unique constraint (PostgreSQL auto-names it users_email_key)
            # Try multiple possible names since naming depends on how the DB was created
            for old_name in ("users_email_key", "uq_users_email", "ix_users_email"):
                try:
                    conn.execute(text(f"ALTER TABLE users DROP CONSTRAINT IF EXISTS {old_name}"))
                except Exception:
                    pass
            # Drop any standalone unique index on email
            for idx in inspector.get_indexes("users"):
                if idx.get("unique") and idx.get("column_names") == ["email"]:
                    try:
                        conn.execute(text(f"DROP INDEX IF EXISTS {idx['name']}"))
                    except Exception:
                        pass
            conn.execute(text(
                "CREATE UNIQUE INDEX uq_users_email_active ON users (email) WHERE is_deleted = 0"
            ))
        else:
            # SQLite: drop any standalone unique index on email, then create partial index
            for idx in inspector.get_indexes("users"):
                if idx.get("unique") and idx.get("column_names") == ["email"]:
                    try:
                        conn.execute(text(f"DROP INDEX IF EXISTS \"{idx['name']}\""))
                    except Exception:
                        pass
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_active ON users (email) WHERE is_deleted = 0"
            ))
        changed = True
    return changed


def ensure_epics_soft_delete_columns(engine: Engine) -> bool:
    """Add is_deleted and deleted_at columns to the epics table if missing."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("epics"):
            return False
        existing = {c["name"] for c in inspector.get_columns("epics")}
        changed = False
        if "is_deleted" not in existing:
            conn.execute(text("ALTER TABLE epics ADD COLUMN is_deleted SMALLINT NOT NULL DEFAULT 0"))
            changed = True
        if "deleted_at" not in existing:
            conn.execute(text("ALTER TABLE epics ADD COLUMN deleted_at TIMESTAMP"))
            changed = True
        return changed


def ensure_sprints_unique_constraint(engine: Engine) -> bool:
    """Add partial unique index on (organization_id, slug) for active sprints."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("sprints"):
            return False
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("sprints")}
        if "uq_sprints_org_slug_active" in existing_indexes:
            return False
        dialect = conn.dialect.name
        if dialect == "postgresql":
            conn.execute(text(
                "CREATE UNIQUE INDEX uq_sprints_org_slug_active "
                "ON sprints (organization_id, slug) WHERE is_deleted = 0"
            ))
        else:
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_sprints_org_slug_active "
                "ON sprints (organization_id, slug) WHERE is_deleted = 0"
            ))
        return True


def ensure_task_statuses_unique_constraint(engine: Engine) -> bool:
    """Add partial unique index on (organization_id, slug) for active task statuses."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("task_statuses"):
            return False
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("task_statuses")}
        if "uq_task_statuses_org_slug_active" in existing_indexes:
            return False
        dialect = conn.dialect.name
        if dialect == "postgresql":
            conn.execute(text(
                "CREATE UNIQUE INDEX uq_task_statuses_org_slug_active "
                "ON task_statuses (organization_id, slug) WHERE is_deleted = 0"
            ))
        else:
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_task_statuses_org_slug_active "
                "ON task_statuses (organization_id, slug) WHERE is_deleted = 0"
            ))
        return True


def ensure_allow_delegate_column(engine: Engine) -> bool:
    """Add correctly-spelled allow_delegate column to tasks table.
    Migrates data from the legacy allow_deligate column if present."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("tasks"):
            return False
        existing = {c["name"] for c in inspector.get_columns("tasks")}
        if "allow_delegate" in existing:
            return False
        conn.execute(text("ALTER TABLE tasks ADD COLUMN allow_delegate SMALLINT NOT NULL DEFAULT 0"))
        if "allow_deligate" in existing:
            conn.execute(text("UPDATE tasks SET allow_delegate = allow_deligate WHERE allow_deligate IS NOT NULL"))
        return True


def ensure_help_articles_fts_index(engine: Engine) -> bool:
    """Create a GIN full-text search index on help_articles for PostgreSQL,
    or a regular title/content index for SQLite."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("help_articles"):
            return False
        dialect = conn.dialect.name
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("help_articles")}
        if "ix_help_articles_fts" in existing_indexes:
            return False
        if dialect == "postgresql":
            conn.execute(text(
                "CREATE INDEX ix_help_articles_fts ON help_articles "
                "USING gin(to_tsvector('english', COALESCE(title, '') || ' ' || COALESCE(content, '')))"
            ))
        else:
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_help_articles_fts ON help_articles (title, content)"
            ))
        return True


def ensure_password_reset_token_columns(engine: Engine) -> bool:
    """Add password_reset_token and password_reset_token_expires columns to users for
    one-time-use reset token enforcement."""
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("users"):
            return False
        existing = {c["name"] for c in inspector.get_columns("users")}
        added = False
        if "password_reset_token" not in existing:
            conn.execute(text("ALTER TABLE users ADD COLUMN password_reset_token TEXT"))
            added = True
        if "password_reset_token_expires" not in existing:
            conn.execute(text("ALTER TABLE users ADD COLUMN password_reset_token_expires TIMESTAMP"))
            added = True
        return added


def ensure_help_models_partial_unique_index(engine: Engine) -> bool:
    """Replace the global UNIQUE constraint on help_categories.slug and
    help_articles.slug with a partial unique index that ignores soft-deleted
    rows. Idempotent — safe to invoke on every startup.
    """
    changed = False
    targets = (
        ("help_categories", "uq_help_categories_slug_active"),
        ("help_articles",   "uq_help_articles_slug_active"),
    )
    with engine.begin() as conn:
        inspector = inspect(conn)
        dialect = conn.dialect.name
        for table, index_name in targets:
            if not inspector.has_table(table):
                continue
            existing_indexes = inspector.get_indexes(table)
            existing_names = {idx["name"] for idx in existing_indexes}
            if index_name in existing_names:
                continue

            # Drop any pre-existing global unique constraint / index on slug.
            if dialect == "postgresql":
                for old_name in (f"{table}_slug_key", f"uq_{table}_slug", f"ix_{table}_slug"):
                    try:
                        conn.execute(text(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {old_name}"))
                    except Exception:
                        pass
            for idx in existing_indexes:
                if idx.get("unique") and idx.get("column_names") == ["slug"]:
                    try:
                        if dialect == "postgresql":
                            conn.execute(text(f"DROP INDEX IF EXISTS {idx['name']}"))
                        else:
                            conn.execute(text(f"DROP INDEX IF EXISTS \"{idx['name']}\""))
                    except Exception:
                        pass

            if dialect == "postgresql":
                conn.execute(text(
                    f"CREATE UNIQUE INDEX {index_name} ON {table} (slug) WHERE is_deleted = 0"
                ))
            else:
                conn.execute(text(
                    f"CREATE UNIQUE INDEX IF NOT EXISTS {index_name} ON {table} (slug) WHERE is_deleted = 0"
                ))
            changed = True
    return changed


def ensure_role_is_admin_role_column(engine: Engine) -> bool:
    """Add ``is_admin_role`` column to the roles table and backfill it.

    Only true organization/system admin roles ('admin', 'org-admin',
    'organization-admin', 'super-admin') get ``is_admin_role=1``.
    Project-scoped roles like 'project-admin' must NOT be flagged.
    """
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False
        existing = {c["name"] for c in inspector.get_columns("roles")}
        if "is_admin_role" in existing:
            return False
        conn.execute(text(
            "ALTER TABLE roles ADD COLUMN is_admin_role SMALLINT NOT NULL DEFAULT 0"
        ))
        # Backfill: only mark true org/system admin roles.
        conn.execute(text(
            "UPDATE roles SET is_admin_role = 1 "
            "WHERE LOWER(slug) IN ('admin', 'org-admin', 'organization-admin', 'super-admin')"
        ))
        return True


def fix_project_admin_is_admin_role_flag(engine: Engine) -> bool:
    """Fix incorrect is_admin_role=1 on project-scoped admin roles.

    An earlier migration (ensure_role_is_admin_role_column) used
    ``LIKE '%admin%'`` which incorrectly flagged 'project-admin' as an
    org-level admin role. This repair sets is_admin_role=0 for any role
    whose slug starts with 'project-' to restore correct behaviour.

    Also syncs the users.is_admin column for users whose role does NOT
    have is_admin_role=1, preventing stale privilege escalation.
    """
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("roles"):
            return False
        existing = {c["name"] for c in inspector.get_columns("roles")}
        if "is_admin_role" not in existing:
            return False
        # Fix roles table
        result = conn.execute(text(
            "UPDATE roles SET is_admin_role = 0 "
            "WHERE LOWER(slug) LIKE 'project-%' AND is_admin_role = 1"
        ))
        if result.rowcount > 0:
            changed = True
        # Fix stale users.is_admin for users whose role is NOT an admin role
        result2 = conn.execute(text(
            "UPDATE users SET is_admin = 0 "
            "WHERE is_admin = 1 AND role_id IN ("
            "  SELECT id FROM roles WHERE is_admin_role = 0"
            ")"
        ))
        if result2.rowcount > 0:
            changed = True
    return changed

def ensure_activity_logs_schema(engine: Engine) -> bool:
    """Align the activity_logs table with the current ActivityLog ORM model.

    The old DB schema used (entity_type, entity_id, activity_type, description).
    The new model uses (module, action, meta_value, time).

    Strategy:
    - If the table does not exist yet, create it from scratch with the new schema.
    - If the table already exists (old schema), add the missing new columns so
      existing rows are preserved and new inserts succeed immediately.
    - Old columns (entity_type, entity_id, activity_type, description) are left
      in place; removing them is a separate, non-urgent cleanup step.
    """
    changed = False
    with engine.begin() as conn:
        inspector = inspect(conn)

        if not inspector.has_table("activity_logs"):
            # Fresh install — create with new schema
            if conn.dialect.name == "postgresql":
                conn.execute(text("""
                    CREATE TABLE activity_logs (
                        id          BIGSERIAL PRIMARY KEY,
                        status      SMALLINT    DEFAULT 1,
                        is_deleted  SMALLINT    DEFAULT 0,
                        created_at  TIMESTAMP,
                        updated_at  TIMESTAMP,
                        deleted_at  TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
                        user_id         BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        module      VARCHAR(250) NOT NULL,
                        action      VARCHAR(250) NOT NULL,
                        time        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
                        meta_value  JSONB
                    )
                """))
            else:
                conn.execute(text("""
                    CREATE TABLE activity_logs (
                        id          INTEGER PRIMARY KEY AUTOINCREMENT,
                        status      SMALLINT    DEFAULT 1,
                        is_deleted  SMALLINT    DEFAULT 0,
                        created_at  TIMESTAMP,
                        updated_at  TIMESTAMP,
                        deleted_at  TIMESTAMP,
                        organization_id BIGINT NOT NULL REFERENCES organizations(id),
                        user_id         BIGINT NOT NULL REFERENCES users(id),
                        module      VARCHAR(250) NOT NULL,
                        action      VARCHAR(250) NOT NULL,
                        time        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        meta_value  TEXT
                    )
                """))
            # Indexes
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_activity_logs_organization_id "
                "ON activity_logs (organization_id)"
            ))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_activity_logs_user_id "
                "ON activity_logs (user_id)"
            ))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_activity_logs_module "
                "ON activity_logs (module)"
            ))
            return True

        # Table exists — add missing new columns only
        existing = {c["name"] for c in inspector.get_columns("activity_logs")}

        if "module" not in existing:
            conn.execute(text("ALTER TABLE activity_logs ADD COLUMN module VARCHAR(250)"))
            # Back-fill from activity_type if it exists, else default to 'unknown'
            if "activity_type" in existing:
                conn.execute(text(
                    "UPDATE activity_logs SET module = activity_type WHERE module IS NULL"
                ))
            conn.execute(text(
                "UPDATE activity_logs SET module = 'unknown' WHERE module IS NULL"
            ))
            changed = True

        if "action" not in existing:
            conn.execute(text("ALTER TABLE activity_logs ADD COLUMN action VARCHAR(250)"))
            # Back-fill from description or activity_type if available
            if "description" in existing:
                conn.execute(text(
                    "UPDATE activity_logs SET action = COALESCE(NULLIF(description,''), 'unknown') "
                    "WHERE action IS NULL"
                ))
            else:
                conn.execute(text(
                    "UPDATE activity_logs SET action = 'unknown' WHERE action IS NULL"
                ))
            changed = True

        if "meta_value" not in existing:
            # Store as TEXT on both dialects; JSON/JSONB stored as serialised string
            conn.execute(text("ALTER TABLE activity_logs ADD COLUMN meta_value TEXT"))
            changed = True

        if "time" not in existing:
            conn.execute(text("ALTER TABLE activity_logs ADD COLUMN time TIMESTAMP"))
            # Back-fill from created_at
            conn.execute(text(
                "UPDATE activity_logs SET time = COALESCE(created_at, CURRENT_TIMESTAMP) "
                "WHERE time IS NULL"
            ))
            changed = True

        # Ensure indexes exist for the new columns
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_activity_logs_module "
            "ON activity_logs (module)"
        ))

    return changed


def ensure_expense_categories_schema(engine: Engine) -> bool:
    with engine.begin() as conn:
        inspector = inspect(conn)
        if not inspector.has_table('expense_categories'): return False
        columns = {c['name'] for c in inspector.get_columns('expense_categories')}
        changed = False
        if 'is_deleted' not in columns:
            conn.execute(text('ALTER TABLE expense_categories ADD COLUMN is_deleted SMALLINT DEFAULT 0'))
            changed = True
        if 'deleted_at' not in columns:
            conn.execute(text('ALTER TABLE expense_categories ADD COLUMN deleted_at TIMESTAMP'))
            changed = True
        return changed


def ensure_default_leave_types(engine) -> bool:
    """Seed default leave types if they do not exist."""
    import uuid
    from sqlalchemy import text
    try:
        with engine.begin() as conn:
            result = conn.execute(text('SELECT COUNT(*) FROM leave_types')).scalar()
            if result == 0:
                conn.execute(text("""
                    INSERT INTO leave_types (id, organization_id, name, code, is_paid, is_active)
                    VALUES 
                    (:id1, 1, 'Casual Leave', 'CL', true, true),
                    (:id2, 1, 'Sick Leave', 'SL', true, true)
                """), {'id1': str(uuid.uuid4()), 'id2': str(uuid.uuid4())})
                return True
        return False
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("Failed to seed default leave types: %s", e)
        return False

def ensure_leave_tables(engine) -> bool:
    """Run table creation for leave models (already handled by create_all)."""
    return True
