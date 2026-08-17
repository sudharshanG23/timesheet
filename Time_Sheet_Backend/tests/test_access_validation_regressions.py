from datetime import datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.models import ActivityLog, Country, Project, ProjectType, Role, User
from app.utils import get_password_hash
from conftest import TestingSessionLocal


def _current_user(client: TestClient, headers: dict) -> dict:
    response = client.get("/api/users/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _register_and_login(client: TestClient, *, email: str, password: str, name: str) -> dict:
    register_response = client.post(
        "/api/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": name,
        },
    )
    assert register_response.status_code in {200, 201}, register_response.text

    login_response = client.post(
        "/api/auth/login",
        data={"username": email, "password": password},
    )
    assert login_response.status_code == 200, login_response.text
    return {"Authorization": f"Bearer {login_response.json()['access_token']}"}


def _create_country(*, code: str, name: str) -> int:
    db = TestingSessionLocal()
    try:
        existing = db.query(Country).filter(Country.id_code == code).first()
        if existing is not None:
            return existing.id
        country = Country(id_code=code, name=name)
        db.add(country)
        db.commit()
        db.refresh(country)
        return country.id
    finally:
        db.close()


def _create_project_type(organization_id: int, name: str) -> int:
    db = TestingSessionLocal()
    try:
        project_type = ProjectType(
            organization_id=organization_id,
            name=name,
            slug=f"project-type-{uuid4().hex[:8]}",
            status=1,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(project_type)
        db.commit()
        db.refresh(project_type)
        return project_type.id
    finally:
        db.close()


def _set_custom_user_role(
    user_id: int,
    *,
    role_name: str,
    role_slug: str,
    is_admin_role: int = 0,
    is_admin: int = 0,
) -> tuple[int | None, int | None]:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        assert user is not None
        previous = (user.role_id, user.is_admin)
        role = (
            db.query(Role)
            .filter(Role.organization_id == user.organization_id, Role.slug == role_slug)
            .first()
        )
        if role is None:
            role = Role(
                organization_id=user.organization_id,
                name=role_name,
                slug=role_slug,
                is_admin_role=is_admin_role,
                status=1,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(role)
            db.flush()
        user.role_id = role.id
        user.user_roles = role.id
        user.is_admin = is_admin
        db.commit()
        return previous
    finally:
        db.close()


def _restore_user_role(user_id: int, previous: tuple[int | None, int | None]) -> None:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        assert user is not None
        user.role_id = previous[0]
        user.user_roles = previous[0]
        user.is_admin = previous[1]
        db.commit()
    finally:
        db.close()


def _create_activity_log(*, organization_id: int, user_id: int, module: str, action: str) -> None:
    db = TestingSessionLocal()
    try:
        db.add(
            ActivityLog(
                organization_id=organization_id,
                user_id=user_id,
                module=module,
                action=action,
                time=datetime.utcnow(),
                meta_value={"source": "regression-test"},
            )
        )
        db.commit()
    finally:
        db.close()


def _set_client_country(client_id: int, country_id: int | None) -> None:
    db = TestingSessionLocal()
    try:
        from app.models import Client

        client = db.query(Client).filter(Client.id == client_id).first()
        assert client is not None
        client.country_id = country_id
        db.commit()
    finally:
        db.close()


def _set_project_country(project_id: int, country_code: str | None) -> None:
    db = TestingSessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        assert project is not None
        project.country_code = country_code
        db.commit()
    finally:
        db.close()


def _create_user_record(*, organization_id: int, role_id: int | None, department_id: int | None) -> int:
    db = TestingSessionLocal()
    try:
        user = User(
            organization_id=organization_id,
            name=f"Regression User {uuid4().hex[:6]}",
            first_name="Regression",
            last_name="User",
            slug=f"regression-user-{uuid4().hex[:6]}",
            email=f"regression-user-{uuid4().hex[:6]}@example.com",
            password=get_password_hash("Password123!"),
            role_id=role_id,
            user_roles=role_id,
            department_id=department_id,
            designation="Engineer",
            employment_type="full_time",
            employee_id_display=f"EMP-{uuid4().hex[:6]}",
            country_code="IN",
            status=1,
            is_admin=0,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def _set_user_country(user_id: int, country_code: str | None) -> None:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        assert user is not None
        user.country_code = country_code
        db.commit()
    finally:
        db.close()


def test_alias_org_admin_can_read_activity_logs_org_wide(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
):
    admin = _current_user(client, auth_headers)
    alias_admin = _current_user(client, manager_headers)
    previous_role = _set_custom_user_role(
        alias_admin["id"],
        role_name="Organization Admin",
        role_slug="organization-admin",
        is_admin_role=0,
        is_admin=0,
    )
    employee_headers = _register_and_login(
        client,
        email=f"activity-employee-{uuid4().hex[:6]}@example.com",
        password="EmployeePass123!",
        name="Activity Employee",
    )
    employee = _current_user(client, employee_headers)
    suffix = uuid4().hex[:8]
    try:
        _create_activity_log(
            organization_id=admin["organization_id"],
            user_id=admin["id"],
            module=f"AdminModule-{suffix}",
            action="created",
        )
        _create_activity_log(
            organization_id=admin["organization_id"],
            user_id=employee["id"],
            module=f"EmployeeModule-{suffix}",
            action="updated",
        )

        response = client.get(f"/api/activity-logs/logs?search={suffix}", headers=manager_headers)
        assert response.status_code == 200, response.text
        returned_user_ids = {log["user_id"] for log in response.json()["logs"]}
        assert admin["id"] in returned_user_ids
        assert employee["id"] in returned_user_ids
    finally:
        _restore_user_role(alias_admin["id"], previous_role)


def test_non_admin_activity_logs_remain_self_scoped(
    client: TestClient,
    auth_headers: dict,
):
    admin = _current_user(client, auth_headers)
    employee_headers = _register_and_login(
        client,
        email=f"self-scope-{uuid4().hex[:6]}@example.com",
        password="EmployeePass123!",
        name="Self Scope Employee",
    )
    employee = _current_user(client, employee_headers)
    suffix = uuid4().hex[:8]

    _create_activity_log(
        organization_id=admin["organization_id"],
        user_id=admin["id"],
        module=f"AdminOnly-{suffix}",
        action="created",
    )
    _create_activity_log(
        organization_id=admin["organization_id"],
        user_id=employee["id"],
        module=f"EmployeeOnly-{suffix}",
        action="updated",
    )

    response = client.get(f"/api/activity-logs/logs?search={suffix}", headers=employee_headers)
    assert response.status_code == 200, response.text
    returned_user_ids = {log["user_id"] for log in response.json()["logs"]}
    assert returned_user_ids == {employee["id"]}


def test_client_create_rejects_missing_country(client: TestClient, auth_headers: dict):
    response = client.post(
        "/api/clients",
        json={"name": f"Client Missing Country {uuid4().hex[:6]}"},
        headers=auth_headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "country_id is required"


def test_project_create_rejects_missing_country(
    client: TestClient,
    auth_headers: dict,
    current_user_data: dict,
):
    country_id = _create_country(code=f"C{uuid4().hex[:2].upper()}", name=f"Country {uuid4().hex[:6]}")
    client_resp = client.post(
        "/api/clients",
        json={
            "name": f"Project Client {uuid4().hex[:6]}",
            "country_id": country_id,
        },
        headers=auth_headers,
    )
    assert client_resp.status_code in (200, 201), client_resp.text
    project_type_id = _create_project_type(current_user_data["organization_id"], f"Type {uuid4().hex[:6]}")

    response = client.post(
        "/api/projects",
        json={
            "name": f"Project Missing Country {uuid4().hex[:6]}",
            "client_id": client_resp.json()["id"],
            "project_type_id": project_type_id,
            "project_manager_id": current_user_data["id"],
            "status": 1,
            "settings": {"milestone": 0, "epic": 0, "sprint": 0, "timesheet": 1, "task": 1},
        },
        headers=auth_headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "country_code is required"


def test_user_create_rejects_missing_country(client: TestClient, auth_headers: dict):
    response = client.post(
        "/api/users",
        json={
            "name": f"User Missing Country {uuid4().hex[:6]}",
            "email": f"user-missing-country-{uuid4().hex[:6]}@example.com",
        },
        headers=auth_headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "country_code is required"


def test_client_update_rejects_missing_effective_country(client: TestClient, auth_headers: dict):
    country_id = _create_country(code=f"C{uuid4().hex[:2].upper()}", name=f"Country {uuid4().hex[:6]}")
    create_resp = client.post(
        "/api/clients",
        json={
            "name": f"Client For Update {uuid4().hex[:6]}",
            "country_id": country_id,
        },
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    client_id = create_resp.json()["id"]
    _set_client_country(client_id, None)

    update_resp = client.put(
        f"/api/clients/{client_id}",
        json={"name": "Updated Client Name"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 400, update_resp.text
    assert update_resp.json()["detail"] == "country_id is required"


def test_project_update_rejects_missing_effective_country(
    client: TestClient,
    auth_headers: dict,
    current_user_data: dict,
):
    country_id = _create_country(code=f"C{uuid4().hex[:2].upper()}", name=f"Country {uuid4().hex[:6]}")
    client_resp = client.post(
        "/api/clients",
        json={
            "name": f"Project Update Client {uuid4().hex[:6]}",
            "country_id": country_id,
        },
        headers=auth_headers,
    )
    assert client_resp.status_code in (200, 201), client_resp.text
    project_type_id = _create_project_type(current_user_data["organization_id"], f"Type {uuid4().hex[:6]}")
    create_resp = client.post(
        "/api/projects",
        json={
            "name": f"Project For Update {uuid4().hex[:6]}",
            "country_code": "IN",
            "client_id": client_resp.json()["id"],
            "project_type_id": project_type_id,
            "project_manager_id": current_user_data["id"],
            "status": 1,
            "settings": {"milestone": 0, "epic": 0, "sprint": 0, "timesheet": 1, "task": 1},
        },
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]
    _set_project_country(project_id, None)

    update_resp = client.put(
        f"/api/projects/{project_id}",
        json={"name": "Updated Project Name"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 400, update_resp.text
    assert update_resp.json()["detail"] == "country_code is required"


def test_user_update_rejects_missing_effective_country(
    client: TestClient,
    auth_headers: dict,
    current_user_data: dict,
):
    user_id = _create_user_record(
        organization_id=current_user_data["organization_id"],
        role_id=current_user_data.get("role_id"),
        department_id=current_user_data.get("department_id"),
    )
    _set_user_country(user_id, None)

    update_resp = client.put(
        f"/api/users/{user_id}",
        json={"name": "Updated Regression User"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 400, update_resp.text
    assert update_resp.json()["detail"] == "country_code is required"
