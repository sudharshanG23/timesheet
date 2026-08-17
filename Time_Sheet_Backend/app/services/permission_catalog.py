"""Default RBAC permission catalog and matrix metadata."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

ACTION_LABELS = {
    "view": "View",
    "create": "Create",
    "edit": "Update",
    "delete": "Delete",
    "manage": "Manage",
}

CRUD_COLUMNS = [
    {"action": "view", "label": "View"},
    {"action": "create", "label": "Create"},
    {"action": "edit", "label": "Update"},
    {"action": "delete", "label": "Delete"},
]

SPECIAL_COLUMNS = {
    "organization": [
        {"action": "view", "label": "View"},
        {"action": "edit", "label": "Edit"},
    ],
    "settings": [
        {"action": "view", "label": "View"},
        {"action": "edit", "label": "Edit"},
    ],
    "permissions": [
        {"action": "view", "label": "View"},
        {"action": "manage", "label": "Manage"},
    ],
}

CRUD_PERMISSION_MODULES = [
    {"module_key": "employees", "resource_type": "employee", "label": "Employees", "category": "Employees"},
    {"module_key": "roles", "resource_type": "role", "label": "Roles", "category": "Roles"},
    {"module_key": "departments", "resource_type": "department", "label": "Departments", "category": "Departments"},
    {"module_key": "department_categories", "resource_type": "department_category", "label": "Dept Types", "category": "Dept Types"},
    {"module_key": "clients", "resource_type": "client", "label": "Clients", "category": "Clients"},
    {"module_key": "projects", "resource_type": "project", "label": "Projects", "category": "Projects"},
    {"module_key": "project_types", "resource_type": "project_type", "label": "Project Types", "category": "Project Types"},
    {"module_key": "milestones", "resource_type": "milestone", "label": "Milestones", "category": "Milestones"},
    {"module_key": "sprints", "resource_type": "sprint", "label": "Sprints", "category": "Sprints"},
    {"module_key": "epics", "resource_type": "epic", "label": "Epics", "category": "Epics"},
    {"module_key": "task_statuses", "resource_type": "task_status", "label": "Task Status", "category": "Task Status"},
    {"module_key": "help_articles", "resource_type": "help_article", "label": "Help Articles", "category": "Help Articles"},
    {"module_key": "help_categories", "resource_type": "help_category", "label": "Help Categories", "category": "Help Categories"},
    {"module_key": "teams", "resource_type": "team", "label": "Teams", "category": "Teams"},
    {"module_key": "holidays", "resource_type": "holiday", "label": "Holidays", "category": "Holidays"},
    {"module_key": "project_users", "resource_type": "project_user", "label": "Project Users", "category": "Project Users"},
]

SPECIAL_PERMISSION_MODULES = [
    {"module_key": "organization", "resource_type": "organization", "label": "Organization", "category": "Organization"},
    {"module_key": "settings", "resource_type": "settings", "label": "Settings", "category": "Settings"},
    {"module_key": "permissions", "resource_type": "permission", "label": "Permissions", "category": "Permissions"},
]

CANONICAL_ROLE_KEYS = {
    "system-admin": "system-admin",
    "project-manager": "project-manager",
    "employee": "employee",
}

_SYSTEM_ADMIN_ROLE_ALIASES = {
    "admin",
    "org-admin",
    "organization-admin",
    "system-admin",
    "super-admin",
}
_PROJECT_MANAGER_ROLE_ALIASES = {
    "project-manager",
    "project-admin",
    "manager",
    "team-lead",
    "lead",
}
_EMPLOYEE_ROLE_ALIASES = {
    "employee",
    "project-user",
    "user",
    "member",
}

PERMISSION_INHERITANCE_RULES = [
    {"parent_module_key": "departments", "child_module_key": "department_categories", "actions": ["view", "create", "edit", "delete"]},
    {"parent_module_key": "projects", "child_module_key": "project_types", "actions": ["view", "create", "edit", "delete"]},
]

FRONTEND_ACCESS_GROUPS = [
    {
        "group_key": "primary",
        "label": "Primary",
        "items": [
            {"label": "Dashboard", "page_key": "home"},
            {"label": "Tasks", "page_key": "tasks"},
            {"label": "Report", "page_key": "reports"},
            {"label": "Help Center", "page_key": "help"},
            {"label": "Settings", "page_key": "settings"},
        ],
    },
    {
        "group_key": "masters",
        "label": "Masters",
        "parent_page_key": "masters",
        "items": [
            {"label": "Departments", "page_key": "departments"},
            {"label": "Dept Types", "page_key": "department_categories"},
            {"label": "Clients", "page_key": "clients"},
            {"label": "Project Types", "page_key": "project_types"},
            {"label": "Roles", "page_key": "roles"},
            {"label": "Users", "page_key": "employees"},
            {"label": "Task Status", "page_key": "task_statuses"},
            {"label": "Help Articles", "page_key": "help_articles"},
            {"label": "Help Categories", "page_key": "help_categories"},
        ],
    },
    {
        "group_key": "project",
        "label": "Project",
        "parent_page_key": "project",
        "items": [
            {"label": "Projects", "page_key": "projects"},
            {"label": "Milestones", "page_key": "milestones"},
            {"label": "Sprints", "page_key": "sprints"},
            {"label": "Epics", "page_key": "epics"},
            {"label": "Project Users", "page_key": "project_users"},
        ],
    },
    {
        "group_key": "timesheet",
        "label": "Timesheet",
        "parent_page_key": "timesheets",
        "items": [
            {"label": "My Timesheet", "page_key": "timesheets"},
            {"label": "Timesheet Approvals", "page_key": "timesheet_approvals"},
        ],
    },
    {
        "group_key": "extras",
        "label": "Extras",
        "parent_page_key": "extras",
        "items": [
            {"label": "Org Settings", "page_key": "org_settings"},
            {"label": "Teams", "page_key": "teams"},
            {"label": "My Expense", "page_key": "my_expense"},
            {"label": "Approvals", "page_key": "approvals"},
            {"label": "Manager View", "page_key": "manager_dashboards"},
            {"label": "Executive View", "page_key": "executive_dashboards"},
            {"label": "Capacity", "page_key": "capacity"},
            {"label": "Templates", "page_key": "templates"},
            {"label": "Automation", "page_key": "automation"},
            {"label": "AI", "page_key": "ai"},
            {"label": "Support", "page_key": "support"},
            {"label": "Holidays", "page_key": "holidays"},
            {"label": "Timesheet Entries", "page_key": "timesheet_entries"},
            {"label": "Email History", "page_key": "email_logs"},
        ],
    },
]

_MODULE_BY_KEY = {module["module_key"]: module for module in CRUD_PERMISSION_MODULES + SPECIAL_PERMISSION_MODULES}
_GROUP_PARENT_BY_CHILD = {
    item["page_key"]: group["parent_page_key"]
    for group in FRONTEND_ACCESS_GROUPS
    if group.get("parent_page_key")
    for item in group["items"]
}
_KNOWN_FRONTEND_PAGE_KEYS = {
    item["page_key"]
    for group in FRONTEND_ACCESS_GROUPS
    for item in group["items"]
}
for group in FRONTEND_ACCESS_GROUPS:
    if group.get("parent_page_key"):
        _KNOWN_FRONTEND_PAGE_KEYS.add(group["parent_page_key"])

LEGACY_ROLE_FRONTEND_ACCESS_MAP = {
    "system-admin": [
        "home", "tasks", "reports", "help", "settings", "masters", "departments",
        "department_categories", "clients", "project_types", "projects", "roles",
        "employees", "task_statuses", "help_articles", "help_categories", "project",
        "milestones", "sprints", "epics", "project_users", "timesheets",
        "timesheet_approvals", "extras", "org_settings", "teams", "my_expense",
        "approvals", "manager_dashboards", "executive_dashboards", "capacity",
        "templates", "automation", "ai", "support", "holidays", "timesheet_entries",
        "email_logs",
    ],
    "project-manager": ["home", "project", "projects", "milestones", "sprints", "epics", "tasks", "reports", "timesheets", "timesheet_approvals"],
    "employee": ["home", "tasks", "timesheets", "timesheet_approvals"],
    "organization-admin": [
        "home", "tasks", "reports", "help", "settings",
        "masters", "departments", "department_categories", "clients", "project_types", "projects", "roles", "employees", "task_statuses", "help_articles", "help_categories",
        "project", "milestones", "sprints", "epics", "project_users",
        "timesheets", "timesheet_approvals",
        "extras", "org_settings", "teams", "my_expense", "approvals", "manager_dashboards", "executive_dashboards", "capacity", "templates", "automation", "ai", "support", "holidays", "timesheet_entries", "email_logs",
    ],
    "project-admin": [
        "home", "tasks", "reports", "help", "settings",
        "project", "projects", "milestones", "sprints", "epics",
        "timesheets", "timesheet_approvals",
        "extras", "support",
    ],
    "manager": [
        "home", "tasks", "reports", "help", "settings",
        "project", "projects", "milestones", "sprints", "epics",
        "timesheets", "timesheet_approvals",
        "extras", "support",
    ],
    "project-user": [
        "home", "tasks", "help", "settings",
        "timesheets", "timesheet_approvals",
        "extras", "support",
    ],
    "client": [
        "home", "tasks", "help", "settings",
        "timesheets", "timesheet_approvals",
        "extras", "support",
    ],
    "user": [
        "home", "tasks", "help", "settings",
        "timesheets", "timesheet_approvals",
        "extras", "support",
    ],
}


def _display_name(action: str, label: str) -> str:
    return f"{ACTION_LABELS.get(action, action.title())} {label}".strip()


def _description(action: str, label: str) -> str:
    if action == "view":
        return f"View {label.lower()}."
    if action == "create":
        return f"Create {label.lower()}."
    if action == "edit":
        return f"Update {label.lower()}."
    if action == "delete":
        return f"Delete {label.lower()}."
    if action == "manage":
        return f"Manage {label.lower()}."
    return f"{ACTION_LABELS.get(action, action.title())} {label.lower()}."


def build_default_permission_catalog() -> list[dict[str, Any]]:
    catalog: list[dict[str, Any]] = []
    for module in CRUD_PERMISSION_MODULES:
        for column in CRUD_COLUMNS:
            action = column["action"]
            resource_type = module["resource_type"]
            catalog.append(
                {
                    "key": f"{resource_type}.{action}",
                    "name": f"{resource_type}.{action}",
                    "display_name": _display_name(action, module["label"]),
                    "description": _description(action, module["label"]),
                    "resource_type": resource_type,
                    "action": action,
                    "category": module["category"],
                }
            )
    for module in SPECIAL_PERMISSION_MODULES:
        for column in SPECIAL_COLUMNS[module["module_key"]]:
            action = column["action"]
            resource_type = module["resource_type"]
            catalog.append(
                {
                    "key": f"{resource_type}.{action}",
                    "name": f"{resource_type}.{action}",
                    "display_name": _display_name(action, module["label"]),
                    "description": _description(action, module["label"]),
                    "resource_type": resource_type,
                    "action": action,
                    "category": module["category"],
                }
            )
    return catalog


DEFAULT_PERMISSION_CATALOG = build_default_permission_catalog()


def get_permission_matrix() -> dict[str, Any]:
    return {
        "crud_columns": deepcopy(CRUD_COLUMNS),
        "crud_modules": [
            {
                "module_key": module["module_key"],
                "label": module["label"],
                "resource_type": module["resource_type"],
                "columns": deepcopy(CRUD_COLUMNS),
            }
            for module in CRUD_PERMISSION_MODULES
        ],
        "special_modules": [
            {
                "module_key": module["module_key"],
                "label": module["label"],
                "resource_type": module["resource_type"],
                "columns": deepcopy(SPECIAL_COLUMNS[module["module_key"]]),
            }
            for module in SPECIAL_PERMISSION_MODULES
        ],
        "frontend_access_groups": deepcopy(FRONTEND_ACCESS_GROUPS),
        "inheritance_rules": deepcopy(PERMISSION_INHERITANCE_RULES),
    }


def get_known_frontend_page_keys() -> set[str]:
    return set(_KNOWN_FRONTEND_PAGE_KEYS)


def get_parent_page_key(page_key: str) -> str | None:
    return _GROUP_PARENT_BY_CHILD.get(page_key)


def normalize_role_identifier(value: str | None) -> str:
    return (value or "").strip().lower().replace("_", "-").replace(" ", "-")


def resolve_canonical_role_key(
    role_name: str | None = None,
    role_slug: str | None = None,
    is_admin_role: int | bool | None = 0,
) -> str | None:
    if isinstance(is_admin_role, (int, bool)) and int(is_admin_role or 0) == 1:
        return CANONICAL_ROLE_KEYS["system-admin"]

    normalized_slug = normalize_role_identifier(role_slug)
    normalized_name = normalize_role_identifier(role_name)

    if normalized_slug in _SYSTEM_ADMIN_ROLE_ALIASES or normalized_name in _SYSTEM_ADMIN_ROLE_ALIASES:
        return CANONICAL_ROLE_KEYS["system-admin"]
    if normalized_slug in _PROJECT_MANAGER_ROLE_ALIASES or normalized_name in _PROJECT_MANAGER_ROLE_ALIASES:
        return CANONICAL_ROLE_KEYS["project-manager"]
    if normalized_slug in _EMPLOYEE_ROLE_ALIASES or normalized_name in _EMPLOYEE_ROLE_ALIASES:
        return CANONICAL_ROLE_KEYS["employee"]
    return None


def resolve_legacy_frontend_access(role_name: str | None = None, role_slug: str | None = None) -> list[str]:
    key = resolve_canonical_role_key(role_name=role_name, role_slug=role_slug)
    normalized_slug = normalize_role_identifier(role_slug)
    normalized_name = normalize_role_identifier(role_name)

    if key is None and (normalized_slug == "client" or normalized_name == "client"):
        key = "client"
    elif key is None:
        key = "employee"

    return normalize_accessible_pages(LEGACY_ROLE_FRONTEND_ACCESS_MAP.get(key, []))


def expand_inherited_permission_keys(permission_keys: list[str] | set[str] | None) -> list[str]:
    normalized = {str(key).strip() for key in (permission_keys or []) if str(key).strip()}
    changed = True
    while changed:
        changed = False
        for rule in PERMISSION_INHERITANCE_RULES:
            parent = _MODULE_BY_KEY[rule["parent_module_key"]]
            child = _MODULE_BY_KEY[rule["child_module_key"]]
            for action in rule["actions"]:
                parent_key = f"{parent['resource_type']}.{action}"
                child_key = f"{child['resource_type']}.{action}"
                if parent_key in normalized and child_key not in normalized:
                    normalized.add(child_key)
                    changed = True
    return sorted(normalized)


def normalize_accessible_pages(value: Any, *, strict: bool = False) -> list[str]:
    import json

    if value is None:
        pages: list[str] = []
    elif isinstance(value, str):
        raw = value.strip()
        if raw == "":
            pages = []
        else:
            try:
                parsed = json.loads(raw)
            except Exception as exc:
                raise ValueError("Accessible Menus must be a valid JSON array.") from exc
            if isinstance(parsed, dict):
                parsed = parsed.get("pages", [])
            if not isinstance(parsed, list):
                raise ValueError("Accessible Menus must be a valid JSON array.")
            pages = [str(item).strip() for item in parsed if str(item).strip()]
    elif isinstance(value, dict):
        parsed = value.get("pages", [])
        if not isinstance(parsed, list):
            raise ValueError("Accessible Menus must be a valid JSON array.")
        pages = [str(item).strip() for item in parsed if str(item).strip()]
    elif isinstance(value, list):
        pages = [str(item).strip() for item in value if str(item).strip()]
    else:
        raise ValueError("Accessible Menus must be a valid JSON array.")

    unknown = sorted({page for page in pages if page not in _KNOWN_FRONTEND_PAGE_KEYS})
    if strict and unknown:
        raise ValueError(f"Unknown page keys: {', '.join(unknown)}")

    normalized = {page for page in pages if page in _KNOWN_FRONTEND_PAGE_KEYS}
    for page in list(normalized):
        parent = _GROUP_PARENT_BY_CHILD.get(page)
        if parent:
            normalized.add(parent)
    return sorted(normalized)
