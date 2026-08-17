"""Tests for the organization chart API."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.models import Department, Role, User
from app.models.department import DeptManager
from app.routers.organization_chart import _hierarchy_levels, _infer_demo_hierarchy
from conftest import TestingSessionLocal


@contextmanager
def direct_db_session():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _unique_suffix() -> str:
    return uuid4().hex[:8]


def _current_user(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.get("/api/users/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _ensure_employee_role(db, *, organization_id: int) -> Role:
    role = (
        db.query(Role)
        .filter(
            Role.organization_id == organization_id,
            Role.slug == "employee",
            Role.is_deleted == 0,
        )
        .first()
    )
    assert role is not None
    return role


def _create_department(
    db,
    *,
    organization_id: int,
    name: str,
    manager_id: int | None = None,
) -> Department:
    department = Department(
        organization_id=organization_id,
        name=name,
        slug=f"{name.lower().replace(' ', '-')}-{_unique_suffix()}",
        manager_id=manager_id,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        status=1,
    )
    db.add(department)
    db.commit()
    db.refresh(department)
    return department


def _create_user(
    db,
    *,
    organization_id: int,
    department_id: int,
    role_id: int,
    name: str,
    email: str,
    report_to: int | None = None,
    designation: str = "Engineer",
    status: int = 1,
) -> User:
    first_name, _, last_name = name.partition(" ")
    user = User(
        organization_id=organization_id,
        name=name,
        first_name=first_name,
        last_name=last_name or first_name,
        slug=f"{name.lower().replace(' ', '-')}-{_unique_suffix()}",
        email=email,
        password="hashed-password",
        role_id=role_id,
        user_roles=role_id,
        department_id=department_id,
        designation=designation,
        employment_type="Full-Time",
        employee_id_display=f"EMP-{_unique_suffix()}",
        report_to=report_to,
        status=status,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _snapshot_user(user: User) -> dict[str, int | str | None]:
    return {
        "id": int(user.id),
        "name": user.name,
        "designation": user.designation,
        "department_id": int(user.department_id) if user.department_id is not None else None,
        "employee_id_display": user.employee_id_display,
        "email": user.email,
    }


def _snapshot_department(department: Department) -> dict[str, int | str | None]:
    return {
        "id": int(department.id),
        "name": department.name,
    }


def test_organization_chart_returns_roots_and_hierarchy(client: TestClient, auth_headers: dict):
    current_user = _current_user(client, auth_headers)

    with direct_db_session() as db:
        role = _ensure_employee_role(db, organization_id=int(current_user["organization_id"]))
        department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Org Chart Department {_unique_suffix()}",
        )
        ceo = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Hierarchy CEO",
            email=f"hierarchy-ceo-{_unique_suffix()}@lightidea.dev",
            designation="Chief Executive Officer",
        ))
        manager = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Hierarchy Manager",
            email=f"hierarchy-manager-{_unique_suffix()}@lightidea.dev",
            report_to=int(ceo["id"]),
            designation="Engineering Manager",
        ))
        engineer = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Hierarchy Engineer",
            email=f"hierarchy-engineer-{_unique_suffix()}@lightidea.dev",
            report_to=int(manager["id"]),
            designation="Software Engineer",
        ))
        finance = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Hierarchy Finance",
            email=f"hierarchy-finance-{_unique_suffix()}@lightidea.dev",
            designation="Finance Director",
        ))
        department_data = _snapshot_department(department)

    response = client.get("/api/organization-chart", headers=auth_headers)
    assert response.status_code == 200, response.text

    payload = response.json()
    nodes_by_id = {node["id"]: node for node in payload["nodes"]}

    assert nodes_by_id[int(ceo["id"])]["parentId"] is None
    assert nodes_by_id[int(ceo["id"])]["level"] == 0
    assert nodes_by_id[int(manager["id"])]["parentId"] == int(ceo["id"])
    assert nodes_by_id[int(manager["id"])]["managerName"] == ceo["name"]
    assert nodes_by_id[int(manager["id"])]["level"] == 1
    assert nodes_by_id[int(engineer["id"])]["parentId"] == int(manager["id"])
    assert nodes_by_id[int(engineer["id"])]["level"] == 2
    assert nodes_by_id[int(finance["id"])]["parentId"] is None
    assert nodes_by_id[int(engineer["id"])]["departmentName"] == department_data["name"]
    assert nodes_by_id[int(ceo["id"])]["directReportCount"] >= 1


def test_organization_chart_promotes_hidden_manager_to_root(
    client: TestClient,
    auth_headers: dict,
    monkeypatch,
):
    current_user = _current_user(client, auth_headers)

    with direct_db_session() as db:
        role = _ensure_employee_role(db, organization_id=int(current_user["organization_id"]))
        department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Scoped Department {_unique_suffix()}",
        )
        hidden_manager = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Scoped Hidden Manager",
            email=f"scoped-hidden-{_unique_suffix()}@lightidea.dev",
            designation="Director",
        ))
        visible_user = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Scoped Visible User",
            email=f"scoped-visible-{_unique_suffix()}@lightidea.dev",
            report_to=int(hidden_manager["id"]),
            designation="Analyst",
        ))
        department_data = _snapshot_department(department)

    monkeypatch.setattr("app.routers.organization_chart.is_organization_admin", lambda _user: False)
    monkeypatch.setattr(
        "app.routers.organization_chart._scoped_visible_user_ids",
        lambda _db, _user: {int(visible_user["id"])},
    )

    response = client.get("/api/organization-chart", headers=auth_headers)
    assert response.status_code == 200, response.text

    payload = response.json()
    assert len(payload["nodes"]) == 1
    node = payload["nodes"][0]
    assert node["id"] == visible_user["id"]
    assert node["parentId"] is None
    assert node["level"] == 0
    assert node["name"] == visible_user["name"]
    assert node["designation"] == visible_user["designation"]
    assert node["departmentId"] == visible_user["department_id"]
    assert node["departmentName"] == department_data["name"]
    assert node["email"] == visible_user["email"]
    assert node["employeeIdDisplay"] == visible_user["employee_id_display"]
    assert node["avatarUrl"] is None
    assert node["status"] == 1
    assert node["isDepartmentHead"] is False
    assert node["managerName"] is None
    assert node["directReportCount"] == 0


def test_organization_chart_handles_invalid_and_cyclic_reports(client: TestClient, auth_headers: dict):
    current_user = _current_user(client, auth_headers)

    with direct_db_session() as db:
        role = _ensure_employee_role(db, organization_id=int(current_user["organization_id"]))
        department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Cycle Department {_unique_suffix()}",
        )
        orphan = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Cycle Orphan",
            email=f"cycle-orphan-{_unique_suffix()}@lightidea.dev",
            report_to=999999999,
        ))
        alpha = _create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Cycle Alpha",
            email=f"cycle-alpha-{_unique_suffix()}@lightidea.dev",
            )
        beta = _create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Cycle Beta",
            email=f"cycle-beta-{_unique_suffix()}@lightidea.dev",
            report_to=int(alpha.id),
        )
        alpha.report_to = int(beta.id)
        db.add(alpha)
        db.commit()
        alpha_data = _snapshot_user(alpha)
        beta_data = _snapshot_user(beta)

    response = client.get("/api/organization-chart", headers=auth_headers)
    assert response.status_code == 200, response.text

    nodes_by_id = {node["id"]: node for node in response.json()["nodes"]}
    assert nodes_by_id[int(orphan["id"])]["parentId"] is None
    assert nodes_by_id[int(alpha_data["id"])]["parentId"] is None
    assert nodes_by_id[int(beta_data["id"])]["parentId"] in {None, int(alpha_data["id"])}
    assert nodes_by_id[int(alpha_data["id"])]["parentId"] != int(alpha_data["id"])
    assert nodes_by_id[int(beta_data["id"])]["parentId"] != int(beta_data["id"])


def test_organization_chart_marks_department_heads_from_primary_and_fallback(
    client: TestClient,
    auth_headers: dict,
):
    current_user = _current_user(client, auth_headers)

    with direct_db_session() as db:
        role = _ensure_employee_role(db, organization_id=int(current_user["organization_id"]))

        primary_head = _create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(current_user["department_id"]),
            role_id=int(role.id),
            name="Primary Department Head",
            email=f"primary-head-{_unique_suffix()}@lightidea.dev",
            designation="Head of Delivery",
        )
        fallback_head = _create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(current_user["department_id"]),
            role_id=int(role.id),
            name="Fallback Department Head",
            email=f"fallback-head-{_unique_suffix()}@lightidea.dev",
            designation="Head of QA",
        )
        member = _create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(current_user["department_id"]),
            role_id=int(role.id),
            name="Department Member",
            email=f"department-member-{_unique_suffix()}@lightidea.dev",
            designation="QA Engineer",
        )

        primary_department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Primary Head Department {_unique_suffix()}",
            manager_id=int(primary_head.id),
        )
        fallback_department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Fallback Head Department {_unique_suffix()}",
        )

        primary_head.department_id = int(primary_department.id)
        fallback_head.department_id = int(fallback_department.id)
        member.department_id = int(fallback_department.id)
        db.add_all([primary_head, fallback_head, member])
        db.flush()

        db.add(
            DeptManager(
                organization_id=int(current_user["organization_id"]),
                department_id=int(fallback_department.id),
                manager_id=int(fallback_head.id),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                status=1,
            )
        )
        db.commit()
        primary_head_data = _snapshot_user(primary_head)
        fallback_head_data = _snapshot_user(fallback_head)
        member_data = _snapshot_user(member)

    response = client.get("/api/organization-chart", headers=auth_headers)
    assert response.status_code == 200, response.text

    nodes_by_id = {node["id"]: node for node in response.json()["nodes"]}
    assert nodes_by_id[int(primary_head_data["id"])]["isDepartmentHead"] is True
    assert nodes_by_id[int(fallback_head_data["id"])]["isDepartmentHead"] is True
    assert nodes_by_id[int(member_data["id"])]["isDepartmentHead"] is False


def test_organization_chart_infers_hierarchy_when_reporting_lines_are_missing(
    client: TestClient,
    auth_headers: dict,
):
    current_user = _current_user(client, auth_headers)

    with direct_db_session() as db:
        role = _ensure_employee_role(db, organization_id=int(current_user["organization_id"]))
        department = _create_department(
            db,
            organization_id=int(current_user["organization_id"]),
            name=f"Inferred Hierarchy Department {_unique_suffix()}",
        )
        root = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Inferred Org Admin",
            email=f"inferred-root-{_unique_suffix()}@lightidea.dev",
            designation="Organization Admin",
        ))
        manager = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Inferred Project Manager",
            email=f"inferred-manager-{_unique_suffix()}@lightidea.dev",
            designation="Project Manager",
        ))
        individual = _snapshot_user(_create_user(
            db,
            organization_id=int(current_user["organization_id"]),
            department_id=int(department.id),
            role_id=int(role.id),
            name="Inferred Employee",
            email=f"inferred-employee-{_unique_suffix()}@lightidea.dev",
            designation="Employee",
        ))

    with direct_db_session() as db:
        inferred_users = db.query(User).filter(
            User.id.in_([int(root["id"]), int(manager["id"]), int(individual["id"])])
        ).all()
        parent_by_id = _infer_demo_hierarchy(inferred_users, set())
        levels_by_id = _hierarchy_levels(parent_by_id)
        relevant_levels = sorted(
            levels_by_id[int(user_id)]
            for user_id in [int(root["id"]), int(manager["id"]), int(individual["id"])]
        )

    assert relevant_levels == [0, 1, 2]
