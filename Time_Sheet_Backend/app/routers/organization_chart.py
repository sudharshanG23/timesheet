"""Read-only organization chart API."""
from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Department, User
from app.routers._common import org_scoped_query
from app.routers.users import _scoped_visible_user_ids
from app.services.permission_service import require_permission
from app.utils.role_guards import is_organization_admin

router = APIRouter()


class OrganizationChartNodeResponse(BaseModel):
    id: int
    parentId: int | None = None
    level: int = 0
    name: str
    designation: str | None = None
    departmentId: int | None = None
    departmentName: str | None = None
    email: str
    employeeIdDisplay: str | None = None
    avatarUrl: str | None = None
    status: int
    isDepartmentHead: bool = False
    managerName: str | None = None
    directReportCount: int = 0


class OrganizationChartResponse(BaseModel):
    hierarchySource: str = "reporting"
    nodes: list[OrganizationChartNodeResponse]


def _list_visible_users(db: Session, current_user: User) -> list[User]:
    query = (
        org_scoped_query(db, User)
        .options(joinedload(User.department))
        .order_by(User.name.asc(), User.id.asc())
    )
    if not is_organization_admin(current_user):
        visible_ids = _scoped_visible_user_ids(db, current_user)
        query = query.filter(User.id.in_(visible_ids))
    return query.all()


def _department_head_ids(db: Session) -> set[int]:
    departments = (
        org_scoped_query(db, Department)
        .options(joinedload(Department.managers_assoc))
        .all()
    )
    head_ids: set[int] = set()
    for department in departments:
        if department.manager_id is not None:
            head_ids.add(int(department.manager_id))
            continue
        for association in department.managers_assoc or []:
            if association.manager_id is not None:
                head_ids.add(int(association.manager_id))
    return head_ids


def _sanitize_parent_links(users: list[User]) -> dict[int, int | None]:
    visible_ids = {int(user.id) for user in users}
    parent_by_id: dict[int, int | None] = {}

    for user in users:
        user_id = int(user.id)
        raw_parent_id = getattr(user, "report_to", None)
        if raw_parent_id is None:
            parent_by_id[user_id] = None
            continue

        try:
            parent_id = int(raw_parent_id)
        except (TypeError, ValueError):
            parent_by_id[user_id] = None
            continue

        if parent_id == user_id or parent_id not in visible_ids:
            parent_by_id[user_id] = None
            continue

        parent_by_id[user_id] = parent_id

    for user_id in list(parent_by_id.keys()):
        seen = {user_id}
        current_parent_id = parent_by_id[user_id]
        while current_parent_id is not None:
            if current_parent_id in seen:
                parent_by_id[user_id] = None
                break
            seen.add(current_parent_id)
            current_parent_id = parent_by_id.get(current_parent_id)

    return parent_by_id


def _designation_rank(user: User) -> int:
    designation = (user.designation or "").strip().lower()
    combined = f"{designation} {user.name.lower()} {user.email.lower()}"

    if any(keyword in combined for keyword in ["chief executive", "ceo", "managing director", "founder"]):
        return 0
    if "organization admin" in combined:
        return 0
    if "system admin" in combined:
        return 1
    if any(keyword in combined for keyword in ["director", "head of", "head ", "vp", "vice president"]):
        return 2
    if any(keyword in combined for keyword in ["manager", "lead"]):
        return 3
    if any(keyword in combined for keyword in ["senior", "consultant", "analyst"]):
        return 4
    return 5


def _infer_demo_hierarchy(users: list[User], department_head_ids: set[int]) -> dict[int, int | None]:
    users_by_id = {int(user.id): user for user in users}
    sorted_users = sorted(
        users,
        key=lambda user: (
            _designation_rank(user),
            0 if int(getattr(user, "is_admin", 0) or 0) else 1,
            (user.name or "").strip().lower(),
            int(user.id),
        ),
    )
    if not sorted_users:
        return {}

    root_user = sorted_users[0]
    root_id = int(root_user.id)
    parent_by_id: dict[int, int | None] = {root_id: None}

    department_members: dict[int | None, list[User]] = defaultdict(list)
    for user in users:
        if int(user.id) == root_id:
            continue
        department_members[user.department_id].append(user)

    manager_by_department: dict[int | None, int] = {}
    for department_id, members in department_members.items():
        explicit_head = next(
            (
                int(member.id)
                for member in members
                if int(member.id) in department_head_ids
            ),
            None,
        )
        if explicit_head is not None:
            manager_by_department[department_id] = explicit_head
            continue

        ranked_members = sorted(
            members,
            key=lambda member: (
                _designation_rank(member),
                (member.name or "").strip().lower(),
                int(member.id),
            ),
        )
        if ranked_members:
            manager_by_department[department_id] = int(ranked_members[0].id)

    for department_id, members in department_members.items():
        department_manager_id = manager_by_department.get(department_id)
        for member in sorted(
            members,
            key=lambda user: (
                _designation_rank(user),
                (user.name or "").strip().lower(),
                int(user.id),
            ),
        ):
            user_id = int(member.id)
            if department_manager_id is not None and user_id == department_manager_id:
                parent_by_id[user_id] = root_id
            elif department_manager_id is not None:
                parent_by_id[user_id] = department_manager_id
            else:
                parent_by_id[user_id] = root_id

    for user_id in users_by_id:
        parent_by_id.setdefault(user_id, None if user_id == root_id else root_id)

    return parent_by_id


def _ordered_user_ids(users: list[User], parent_by_id: dict[int, int | None]) -> list[int]:
    users_by_id = {int(user.id): user for user in users}
    children_by_parent: dict[int | None, list[int]] = defaultdict(list)
    for user_id, parent_id in parent_by_id.items():
        children_by_parent[parent_id].append(user_id)

    def sort_key(user_id: int) -> tuple[str, int]:
        user = users_by_id[user_id]
        return ((user.name or "").strip().lower(), user_id)

    for child_ids in children_by_parent.values():
        child_ids.sort(key=sort_key)

    ordered_ids: list[int] = []
    visited: set[int] = set()

    def visit(user_id: int) -> None:
        if user_id in visited:
            return
        visited.add(user_id)
        ordered_ids.append(user_id)
        for child_id in children_by_parent.get(user_id, []):
            visit(child_id)

    for root_id in children_by_parent.get(None, []):
        visit(root_id)

    for user_id in sorted(users_by_id.keys(), key=sort_key):
        visit(user_id)

    return ordered_ids


def _hierarchy_levels(parent_by_id: dict[int, int | None]) -> dict[int, int]:
    levels: dict[int, int] = {}

    def resolve_level(user_id: int, stack: set[int] | None = None) -> int:
        if user_id in levels:
            return levels[user_id]

        if stack is None:
            stack = set()
        if user_id in stack:
            levels[user_id] = 0
            return 0

        stack.add(user_id)
        parent_id = parent_by_id.get(user_id)
        if parent_id is None:
            level = 0
        else:
            level = resolve_level(parent_id, stack) + 1
        stack.remove(user_id)
        levels[user_id] = level
        return level

    for user_id in parent_by_id:
        resolve_level(user_id)

    return levels


def _direct_report_counts(parent_by_id: dict[int, int | None]) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    for parent_id in parent_by_id.values():
        if parent_id is not None:
            counts[parent_id] += 1
    return dict(counts)


@router.get("", response_model=OrganizationChartResponse)
def get_organization_chart(
    db: Session = Depends(get_db),
    current_user: User = require_permission("employee.view"),
):
    users = _list_visible_users(db, current_user)
    if not users:
        return OrganizationChartResponse(nodes=[])

    department_head_ids = _department_head_ids(db)
    parent_by_id = _sanitize_parent_links(users)
    hierarchy_source = "reporting"
    if all(parent_id is None for parent_id in parent_by_id.values()) and len(users) > 1:
        parent_by_id = _infer_demo_hierarchy(users, department_head_ids)
        hierarchy_source = "inferred"
    ordered_ids = _ordered_user_ids(users, parent_by_id)
    levels_by_id = _hierarchy_levels(parent_by_id)
    direct_report_counts = _direct_report_counts(parent_by_id)
    users_by_id = {int(user.id): user for user in users}

    nodes = [
        OrganizationChartNodeResponse(
            id=user_id,
            parentId=parent_by_id[user_id],
            level=levels_by_id.get(user_id, 0),
            name=users_by_id[user_id].name,
            designation=users_by_id[user_id].designation,
            departmentId=users_by_id[user_id].department_id,
            departmentName=users_by_id[user_id].department.name if users_by_id[user_id].department else None,
            email=users_by_id[user_id].email,
            employeeIdDisplay=users_by_id[user_id].employee_id_display,
            avatarUrl=users_by_id[user_id].avatar_url,
            status=int(users_by_id[user_id].status or 0),
            isDepartmentHead=user_id in department_head_ids,
            managerName=(
                users_by_id[parent_by_id[user_id]].name
                if parent_by_id[user_id] is not None and parent_by_id[user_id] in users_by_id
                else None
            ),
            directReportCount=direct_report_counts.get(user_id, 0),
        )
        for user_id in ordered_ids
    ]

    return OrganizationChartResponse(hierarchySource=hierarchy_source, nodes=nodes)
