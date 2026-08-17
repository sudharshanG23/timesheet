"""Tests for direct project membership creation."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.models import ProjectUser, Role, User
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


def _register_user(
    client: TestClient,
    *,
    email: str,
    password: str,
    name: str = "Test User",
    organization_id: int | None = None,
):
    payload = {
        "name": name,
        "email": email,
        "password": password,
        "confirm_password": password,
    }
    if organization_id is not None:
        payload["organization_id"] = organization_id
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _login_headers(client: TestClient, *, email: str, password: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _promote_user_to_admin(email: str) -> User:
    with direct_db_session() as db:
        user = db.query(User).filter(User.email == email, User.is_deleted == 0).first()
        assert user is not None
        admin_role = (
            db.query(Role)
            .filter(
                Role.organization_id == user.organization_id,
                Role.slug == "system-admin",
                Role.is_deleted == 0,
            )
            .first()
        )
        if admin_role is None:
            admin_role = Role(
                organization_id=user.organization_id,
                name="System Admin",
                slug="system-admin",
                is_admin_role=1,
                accessible_pages="[]",
                status=1,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(admin_role)
            db.flush()
        user.role_id = admin_role.id
        user.user_roles = admin_role.id
        user.is_admin = 1
        db.commit()
        db.refresh(user)
        return user


def _ensure_role(db, *, organization_id: int, name: str, slug: str | None = None, is_admin_role: int = 0) -> Role:
    role = (
        db.query(Role)
        .filter(
            Role.organization_id == organization_id,
            Role.name.ilike(name),
            Role.is_deleted == 0,
        )
        .first()
    )
    if role is None:
        role = Role(
            organization_id=organization_id,
            name=name,
            slug=slug or name.lower().replace(" ", "-"),
            accessible_pages="[]",
            status=1,
            is_admin_role=is_admin_role,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(role)
        db.flush()
    return role


def _create_admin_context(client: TestClient) -> dict[str, int | str | dict[str, str]]:
    suffix = _unique_suffix()
    email = f"project-admin-{suffix}@lightidea.dev"
    password = "AdminPass123!"
    _register_user(client, email=email, password=password, name="Project Admin User")
    admin_user = _promote_user_to_admin(email)
    headers = _login_headers(client, email=email, password=password)

    me_response = client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200, me_response.text
    current_user = me_response.json()

    client_response = client.post(
        "/api/clients",
        json={
            "client_id": f"CLIENT-{suffix}",
            "name": f"Project User Client {suffix}",
        },
        headers=headers,
    )
    assert client_response.status_code in (200, 201), client_response.text

    project_type_response = client.post(
        "/api/project-types",
        json={"name": f"Project User Type {suffix}"},
        headers=headers,
    )
    assert project_type_response.status_code in (200, 201), project_type_response.text

    project_response = client.post(
        "/api/projects/",
        json={
            "name": f"Project User Project {suffix}",
            "code": f"PRJ-{suffix[:6].upper()}",
            "client_id": client_response.json()["id"],
            "project_type_id": project_type_response.json()["id"],
            "project_manager_id": current_user["id"],
            "description": "Project user flow test project",
            "status": 1,
        },
        headers=headers,
    )
    assert project_response.status_code in (200, 201), project_response.text

    return {
        "headers": headers,
        "organization_id": int(admin_user.organization_id),
        "project_id": int(project_response.json()["id"]),
        "admin_user_id": int(current_user["id"]),
    }


def test_create_project_user_with_role_key_creates_membership_and_role(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        assert member is not None

    response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "project-manager",
            "status": 1,
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["project_id"] == admin_context["project_id"]
    assert payload["user_id"] == member.id
    assert payload["role_name"] == "Project Manager"
    assert payload["status"] == 1

    with direct_db_session() as db:
        membership = (
            db.query(ProjectUser)
            .filter(
                ProjectUser.project_id == admin_context["project_id"],
                ProjectUser.user_id == member.id,
                ProjectUser.is_deleted == 0,
            )
            .first()
        )
        assert membership is not None
        role = db.query(Role).filter(Role.id == membership.role_id).first()
        assert role is not None
        assert role.name == "Project Manager"


def test_create_project_user_rejects_invalid_project_role(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-invalid-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member Invalid",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        assert member is not None

    response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "manager",
            "status": 1,
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Project memberships only support Project Manager and Employee roles"


def test_create_project_user_requires_reporting_to_for_project_user(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-reporting-required-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member Missing Reporting",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        assert member is not None

    response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "employee",
            "status": 1,
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Reporting To is required for Employee memberships"


def test_create_project_user_accepts_valid_reporting_to(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-valid-reporting-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member Valid Reporter",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        assert member is not None

    response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "employee",
            "reporting_to": admin_context["admin_user_id"],
            "status": 1,
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["reporting_to"] == admin_context["admin_user_id"]
    assert payload["reporting_to_name"] == "Project Admin User"


def test_create_project_user_rejects_ineligible_reporting_to_user(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-invalid-reporting-{_unique_suffix()}@lightidea.dev"
    reporter_email = f"invalid-reporter-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member Invalid Reporter",
        organization_id=admin_context["organization_id"],
    )
    _register_user(
        client,
        email=reporter_email,
        password=member_password,
        name="Regular Reporter",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        reporter = db.query(User).filter(User.email == reporter_email, User.is_deleted == 0).first()
        assert member is not None
        assert reporter is not None

    response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "employee",
            "reporting_to": reporter.id,
            "status": 1,
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 400, response.text
    assert "system admin or project manager" in response.json()["detail"].lower()


def test_update_project_user_rejects_ineligible_reporting_to_user(client: TestClient):
    admin_context = _create_admin_context(client)
    member_email = f"member-update-reporting-{_unique_suffix()}@lightidea.dev"
    reporter_email = f"invalid-update-reporter-{_unique_suffix()}@lightidea.dev"
    member_password = "MemberPass123!"
    _register_user(
        client,
        email=member_email,
        password=member_password,
        name="Project Member Update Reporter",
        organization_id=admin_context["organization_id"],
    )
    _register_user(
        client,
        email=reporter_email,
        password=member_password,
        name="Regular Update Reporter",
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        reporter = db.query(User).filter(User.email == reporter_email, User.is_deleted == 0).first()
        assert member is not None
        assert reporter is not None

    create_response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "employee",
            "reporting_to": admin_context["admin_user_id"],
            "status": 1,
        },
        headers=admin_context["headers"],
    )
    assert create_response.status_code == 200, create_response.text

    update_response = client.put(
        f"/api/project-users/{create_response.json()['id']}",
        json={"reporting_to": reporter.id},
        headers=admin_context["headers"],
    )

    assert update_response.status_code == 400, update_response.text
    assert "system admin or project manager" in update_response.json()["detail"].lower()


def test_reporting_options_only_return_eligible_users(client: TestClient):
    admin_context = _create_admin_context(client)
    manager_email = f"manager-{_unique_suffix()}@lightidea.dev"
    project_admin_email = f"membership-admin-{_unique_suffix()}@lightidea.dev"
    regular_email = f"regular-{_unique_suffix()}@lightidea.dev"
    password = "MemberPass123!"

    _register_user(client, email=manager_email, password=password, name="Project Manager User", organization_id=admin_context["organization_id"])
    _register_user(client, email=project_admin_email, password=password, name="Membership Admin User", organization_id=admin_context["organization_id"])
    _register_user(client, email=regular_email, password=password, name="Regular Project User", organization_id=admin_context["organization_id"])

    with direct_db_session() as db:
        manager = db.query(User).filter(User.email == manager_email, User.is_deleted == 0).first()
        project_admin_user = db.query(User).filter(User.email == project_admin_email, User.is_deleted == 0).first()
        regular_user = db.query(User).filter(User.email == regular_email, User.is_deleted == 0).first()
        assert manager is not None
        assert project_admin_user is not None
        assert regular_user is not None
        manager_id = int(manager.id)
        project_admin_user_id = int(project_admin_user.id)
        regular_user_id = int(regular_user.id)

        manager_role = _ensure_role(
            db,
            organization_id=int(admin_context["organization_id"]),
            name="Project Manager",
            slug="project-manager",
        )
        employee_role = _ensure_role(
            db,
            organization_id=int(admin_context["organization_id"]),
            name="Employee",
            slug="employee",
        )
        membership_admin_role = _ensure_role(
            db,
            organization_id=int(admin_context["organization_id"]),
            name="Project Manager",
            slug="project-manager",
        )

        manager.role_id = manager_role.id
        manager.user_roles = manager_role.id
        project_admin_user.role_id = employee_role.id
        project_admin_user.user_roles = employee_role.id
        regular_user.role_id = employee_role.id
        regular_user.user_roles = employee_role.id

        db.add(
            ProjectUser(
                organization_id=int(admin_context["organization_id"]),
                project_id=int(admin_context["project_id"]),
                user_id=project_admin_user_id,
                role_id=membership_admin_role.id,
                status=1,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
        )
        db.commit()

    response = client.get(
        f"/api/project-users/{admin_context['project_id']}/reporting-options",
        headers=admin_context["headers"],
    )

    assert response.status_code == 200, response.text
    option_ids = {item["id"] for item in response.json()}
    assert int(admin_context["admin_user_id"]) in option_ids
    assert manager_id in option_ids
    assert project_admin_user_id in option_ids
    assert regular_user_id not in option_ids


def test_list_project_users_supports_search(client: TestClient):
    admin_context = _create_admin_context(client)
    suffix = _unique_suffix()
    member_email = f"member-search-{suffix}@lightidea.dev"
    member_password = "MemberPass123!"
    member_name = f"Searchable Member {suffix}"

    _register_user(
        client,
        email=member_email,
        password=member_password,
        name=member_name,
        organization_id=admin_context["organization_id"],
    )

    with direct_db_session() as db:
        member = db.query(User).filter(User.email == member_email, User.is_deleted == 0).first()
        assert member is not None

    create_response = client.post(
        "/api/project-users",
        json={
            "project_id": admin_context["project_id"],
            "user_id": member.id,
            "role_key": "employee",
            "reporting_to": admin_context["admin_user_id"],
            "status": 1,
        },
        headers=admin_context["headers"],
    )
    assert create_response.status_code == 200, create_response.text

    by_user_response = client.get(
        f"/api/project-users?project_id={admin_context['project_id']}&search={suffix}",
        headers=admin_context["headers"],
    )
    assert by_user_response.status_code == 200, by_user_response.text
    by_user_items = by_user_response.json()["items"]
    assert any(item["user_name"] == member_name for item in by_user_items)

    by_role_response = client.get(
        f"/api/project-users?project_id={admin_context['project_id']}&search=Project User",
        headers=admin_context["headers"],
    )
    assert by_role_response.status_code == 200, by_role_response.text
    by_role_items = by_role_response.json()["items"]
    assert any(item["user_id"] == member.id for item in by_role_items)
