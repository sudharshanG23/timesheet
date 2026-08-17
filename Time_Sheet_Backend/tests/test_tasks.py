"""Tests for task CRUD, stats, and auth protection."""
from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.constants import ASSIGNMENT_ACCEPTED, ASSIGNMENT_PENDING
from app.models import Country, Project, ProjectType, ProjectUser, Role, Task, TaskStatusBoard, User
from conftest import TestingSessionLocal


def _create_project_type_record(organization_id: int, name: str) -> dict:
    db = TestingSessionLocal()
    try:
        now = datetime.utcnow()
        project_type = ProjectType(
            organization_id=organization_id,
            name=name,
            slug=f"task-type-{uuid4().hex}",
            status=1,
            created_at=now,
            updated_at=now,
        )
        db.add(project_type)
        db.commit()
        db.refresh(project_type)
        return {"id": project_type.id, "name": project_type.name}
    finally:
        db.close()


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


def _ensure_role(name: str, organization_id: int) -> int:
    requested = name.strip().lower().replace("_", " ")
    if requested in {"admin", "organization admin", "system admin"}:
        name, slug, admin_flag = "System Admin", "system-admin", 1
    elif requested in {"manager", "project admin", "project manager"}:
        name, slug, admin_flag = "Project Manager", "project-manager", 0
    else:
        name, slug, admin_flag = "Employee", "employee", 0
    db = TestingSessionLocal()
    try:
        role = db.query(Role).filter(Role.organization_id == organization_id, Role.name == name).first()
        if role is None:
            now = datetime.utcnow()
            role = Role(
                organization_id=organization_id,
                name=name,
                slug=slug,
                is_admin_role=admin_flag,
                status=1,
                created_at=now,
                updated_at=now,
            )
            db.add(role)
            db.commit()
            db.refresh(role)
        return role.id
    finally:
        db.close()


def _set_user_role(user_id: int, role_name: str, is_admin: int = 0) -> tuple[int | None, int | None]:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        assert user is not None
        previous = (user.role_id, user.is_admin)
        user.role_id = _ensure_role(role_name, user.organization_id)
        user.user_roles = user.role_id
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


def _ensure_country_record(code: str = "IND", name: str = "India") -> dict:
    db = TestingSessionLocal()
    try:
        country = db.query(Country).filter(Country.id_code == code).first()
        if country is None:
            country = Country(id_code=code, name=name)
            db.add(country)
            db.commit()
            db.refresh(country)
        return {"id": country.id, "code": country.id_code, "name": country.name}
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
            now = datetime.utcnow()
            role = Role(
                organization_id=user.organization_id,
                name=role_name,
                slug=role_slug,
                is_admin_role=is_admin_role,
                status=1,
                created_at=now,
                updated_at=now,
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


def _set_project_manager(project_id: int, user_id: int) -> int:
    db = TestingSessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        assert project is not None
        previous = project.project_manager_id
        project.project_manager_id = user_id
        db.commit()
        return previous
    finally:
        db.close()


def _restore_project_manager(project_id: int, previous_user_id: int) -> None:
    db = TestingSessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        assert project is not None
        project.project_manager_id = previous_user_id
        db.commit()
    finally:
        db.close()


def _add_project_user(project_id: int, user_id: int, role_name: str = "employee") -> None:
    db = TestingSessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        assert project is not None
        role_id = _ensure_role(role_name, project.organization_id)
        membership = (
            db.query(ProjectUser)
            .filter(
                ProjectUser.organization_id == project.organization_id,
                ProjectUser.project_id == project_id,
                ProjectUser.user_id == user_id,
            )
            .first()
        )
        if membership is None:
            membership = ProjectUser(
                organization_id=project.organization_id,
                project_id=project_id,
                user_id=user_id,
                role_id=role_id,
                status=1,
                is_deleted=0,
            )
            db.add(membership)
        else:
            membership.role_id = role_id
            membership.status = 1
            membership.is_deleted = 0
        db.commit()
    finally:
        db.close()


def _create_peer_project(source_project_id: int, manager_id: int, suffix: str) -> int:
    db = TestingSessionLocal()
    try:
        source = db.query(Project).filter(Project.id == source_project_id).first()
        assert source is not None
        now = datetime.utcnow()
        project = Project(
            organization_id=source.organization_id,
            name=f"Peer Project {suffix}",
            slug=f"peer-project-{suffix}",
            code=f"PEER-{suffix[:6].upper()}",
            client_id=source.client_id,
            project_type_id=source.project_type_id,
            project_manager_id=manager_id,
            description="Peer project outside manager scope",
            status=1,
            created_at=now,
            updated_at=now,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project.id
    finally:
        db.close()


def _set_task_assignment_status(task_id: int, assignment_status: int | None) -> None:
    db = TestingSessionLocal()
    try:
        task = db.query(Task).filter(Task.id == task_id).first()
        assert task is not None
        task.assignment_status = assignment_status
        db.commit()
    finally:
        db.close()


def _ensure_task_status(name: str, slug: str, organization_id: int, color: str = "#3b82f6") -> int:
    db = TestingSessionLocal()
    try:
        status = (
            db.query(TaskStatusBoard)
            .filter(TaskStatusBoard.organization_id == organization_id, TaskStatusBoard.slug == slug)
            .first()
        )
        if status is None:
            now = datetime.utcnow()
            status = TaskStatusBoard(
                organization_id=organization_id,
                name=name,
                slug=slug,
                color=color,
                sequence=10,
                status=1,
                created_at=now,
                updated_at=now,
            )
            db.add(status)
            db.commit()
            db.refresh(status)
        return status.id
    finally:
        db.close()


def _create_dashboard_task(
    client: TestClient,
    headers: dict,
    sample_task_data: dict,
    *,
    name: str,
    description: str,
    project_id: int | None = None,
    assigned_to: int | None = None,
    status_id: int | None = None,
    assignment_status: int | None = None,
) -> dict:
    payload = {
        **sample_task_data,
        "project_id": project_id or sample_task_data["project_id"],
        "name": name,
        "description": description,
        "assigned_to": assigned_to,
    }
    if status_id is not None:
        payload["status_id"] = status_id
    response = client.post("/api/tasks/", json=payload, headers=headers)
    assert response.status_code in (200, 201), response.text
    task = response.json()
    if assignment_status is not None:
        _set_task_assignment_status(task["id"], assignment_status)
        task["assignment_status"] = assignment_status
    return task


def _create_task_for_assignment(
    client: TestClient,
    headers: dict,
    sample_task_data: dict,
    assigned_to: int,
    reporting_to: int,
    allow_deligate: int | None = None,
) -> dict:
    _add_project_user(sample_task_data["project_id"], assigned_to)
    payload = {
        **sample_task_data,
        "name": f"{sample_task_data['name']} Assignment {uuid4().hex[:6]}",
        "assigned_to": assigned_to,
        "reporting_to": reporting_to,
    }
    if allow_deligate is not None:
        payload["allow_deligate"] = allow_deligate
    response = client.post("/api/tasks/", json=payload, headers=headers)
    assert response.status_code in (200, 201), response.text
    return response.json()


@pytest.fixture
def sample_task_data(client: TestClient, auth_headers: dict, current_user_data: dict):
    suffix = uuid4().hex[:8]
    country = _ensure_country_record()

    client_resp = client.post(
        "/api/clients",
        json={
            "client_id": f"TASKCLIENT-{suffix}",
            "name": f"Task Client {suffix}",
            "country_id": country["id"],
        },
        headers=auth_headers,
    )
    assert client_resp.status_code in (200, 201), client_resp.text

    project_type = _create_project_type_record(
        current_user_data["organization_id"],
        f"Task Type {suffix}",
    )

    project_resp = client.post(
        "/api/projects",
        json={
            "name": f"Task Project {suffix}",
            "code": f"TSK-{suffix[:6].upper()}",
            "country_code": country["code"],
            "client_id": client_resp.json()["id"],
            "project_type_id": project_type["id"],
            "project_manager_id": current_user_data["id"],
            "description": "Task test project",
            "status": 1,
            "settings": {"milestone": 1, "epic": 1, "sprint": 1, "timesheet": 1, "task": 1},
        },
        headers=auth_headers,
    )
    assert project_resp.status_code in (200, 201), project_resp.text

    return {
        "project_id": project_resp.json()["id"],
        "name": f"Test Task {suffix}",
        "priority": 2,
        "description": "A test task description",
        "assigned_to": current_user_data["id"],
    }


def test_create_task(client: TestClient, auth_headers: dict, sample_task_data: dict):
    """Test creating a task."""
    response = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert response.status_code in (200, 201), response.text
    data = response.json()
    assert data["name"] == sample_task_data["name"]
    assert "id" in data


def test_add_task_time_log_uses_task_log_store(client: TestClient, auth_headers: dict, sample_task_data: dict):
    """Task popup time logging should create a task_time_logs entry, not fail via timesheets."""
    create_resp = client.post(
        "/api/tasks/",
        json={**sample_task_data, "estimated_hours": 8},
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]

    log_resp = client.post(
        f"/api/tasks/{task_id}/time-logs",
        json={"duration": 2, "description": "Abstracting"},
        headers=auth_headers,
    )
    assert log_resp.status_code == 201, log_resp.text
    created_log = log_resp.json()
    assert created_log["task_id"] == task_id
    assert created_log["duration"] == 2
    assert created_log["description"] == "Abstracting"

    list_resp = client.get(f"/api/tasks/{task_id}/time-logs", headers=auth_headers)
    assert list_resp.status_code == 200, list_resp.text
    logs = list_resp.json()
    assert len(logs) == 1
    assert logs[0]["id"] == created_log["id"]

    detail_resp = client.get(f"/api/tasks/{task_id}", headers=auth_headers)
    assert detail_resp.status_code == 200, detail_resp.text
    assert detail_resp.json()["logged_hours"] == 2


def test_list_tasks(client: TestClient, auth_headers: dict):
    """Test listing tasks."""
    response = client.get("/api/tasks/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    assert "items" in data
    assert isinstance(data["items"], list)


def test_non_admin_list_tasks_shows_only_assigned_tasks(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee_headers = _register_and_login(
        client,
        email=f"employee-scope-{uuid4().hex[:8]}@lightidea.dev",
        password="EmployeePass123!",
        name="Scoped Employee",
    )
    employee = _current_user(client, employee_headers)
    manager = _current_user(client, manager_headers)
    suffix = uuid4().hex[:8]
    _add_project_user(sample_task_data["project_id"], employee["id"])
    _add_project_user(sample_task_data["project_id"], manager["id"])

    employee_task = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee scoped {suffix}",
        description="Visible to employee only",
        assigned_to=employee["id"],
    )
    manager_task = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Manager scoped {suffix}",
        description="Visible to manager only",
        assigned_to=manager["id"],
    )

    employee_response = client.get(f"/api/tasks?search={suffix}&page_size=50", headers=employee_headers)
    assert employee_response.status_code == 200, employee_response.text
    employee_ids = {item["id"] for item in employee_response.json()["items"]}
    assert employee_task["id"] in employee_ids
    assert manager_task["id"] not in employee_ids

    manager_response = client.get(f"/api/tasks?search={suffix}&page_size=50", headers=manager_headers)
    assert manager_response.status_code == 200, manager_response.text
    manager_ids = {item["id"] for item in manager_response.json()["items"]}
    assert manager_task["id"] in manager_ids
    assert employee_task["id"] not in manager_ids


def test_get_my_tasks(client: TestClient, auth_headers: dict):
    """Test getting current user's tasks."""
    response = client.get("/api/tasks/my", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    assert "items" in data
    assert isinstance(data["items"], list)


def test_get_task_by_id(client: TestClient, auth_headers: dict, sample_task_data: dict):
    """Test getting a task by ID."""
    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]

    response = client.get(f"/api/tasks/{task_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == task_id


def test_update_task(client: TestClient, auth_headers: dict, sample_task_data: dict):
    """Test updating a task."""
    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]

    update_resp = client.put(
        f"/api/tasks/{task_id}",
        json={"name": "Updated Task Name"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "Updated Task Name"


def test_update_task_returns_403_for_existing_task_without_mutation_access(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    outsider_headers = _register_and_login(
        client,
        email=f"outsider-{uuid4().hex[:8]}@lightidea.dev",
        password="OutsiderPass123!",
        name="Outsider User",
    )
    outsider = _current_user(client, outsider_headers)
    _add_project_user(sample_task_data["project_id"], outsider["id"])

    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]

    update_resp = client.put(
        f"/api/tasks/{task_id}",
        json={"name": "Unauthorized change"},
        headers=outsider_headers,
    )
    assert update_resp.status_code == 403, update_resp.text


def test_delete_task(client: TestClient, auth_headers: dict, sample_task_data: dict):
    """Test deleting a task."""
    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]

    delete_resp = client.delete(f"/api/tasks/{task_id}", headers=auth_headers)
    assert delete_resp.status_code == 204

    get_resp = client.get(f"/api/tasks/{task_id}", headers=auth_headers)
    assert get_resp.status_code == 404


def test_project_task_options_include_project_tasks_for_project_members(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    employee_headers = _register_and_login(
        client,
        email=f"timesheet-member-{uuid4().hex[:8]}@lightidea.dev",
        password="TimesheetMember123!",
        name="Timesheet Member",
    )
    employee = _current_user(client, employee_headers)
    _add_project_user(sample_task_data["project_id"], employee["id"])

    created = client.post(
        "/api/tasks/",
        json={**sample_task_data, "name": f"Timesheet Visible {uuid4().hex[:6]}"},
        headers=auth_headers,
    )
    assert created.status_code in (200, 201), created.text

    options_resp = client.get(
        f"/api/tasks/project-task-options?project_id={sample_task_data['project_id']}",
        headers=employee_headers,
    )
    assert options_resp.status_code == 200, options_resp.text
    option_names = {item["name"] for item in options_resp.json()}
    assert created.json()["name"] in option_names


def test_task_stats(client: TestClient, auth_headers: dict):
    """Test task statistics endpoint."""
    response = client.get("/api/tasks/stats", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "by_status" in data


def test_task_not_found(client: TestClient, auth_headers: dict):
    """Test 404 for non-existent task."""
    response = client.get("/api/tasks/999999", headers=auth_headers)
    assert response.status_code == 404


def test_task_requires_auth(client: TestClient):
    """Test that task endpoints require authentication."""
    response = client.get("/api/tasks/")
    assert response.status_code == 401


def test_create_task_with_assignee_creates_assignment_notification(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    reporter = _current_user(client, auth_headers)
    assignee = _current_user(client, manager_headers)
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=assignee["id"],
        reporting_to=reporter["id"],
        allow_deligate=1,
    )

    response = client.get("/api/notifications", headers=manager_headers)
    assert response.status_code == 200, response.text
    notifications = response.json()["items"]
    assert any(
        n["type"] == "TASK_ASSIGNED" and n.get("data", {}).get("task_id") == task["id"]
        for n in notifications
    )


def test_accept_assignment_updates_status_logs_and_notifies_reporter(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    reporter = _current_user(client, auth_headers)
    assignee = _current_user(client, manager_headers)
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=assignee["id"],
        reporting_to=reporter["id"],
        allow_deligate=1,
    )

    response = client.post(f"/api/tasks/{task['id']}/assignment/accept", headers=manager_headers)
    assert response.status_code == 200, response.text
    assert response.json()["assignment_status"] == 1

    logs_resp = client.get(f"/api/tasks/{task['id']}/assignment/logs", headers=auth_headers)
    assert logs_resp.status_code == 200, logs_resp.text
    assert any(log["action"] == 1 for log in logs_resp.json())

    notifications_resp = client.get("/api/notifications", headers=auth_headers)
    assert notifications_resp.status_code == 200, notifications_resp.text
    assert any(
        n["type"] == "TASK_ACCEPTED" and n.get("data", {}).get("task_id") == task["id"]
        for n in notifications_resp.json()["items"]
    )


def test_reject_assignment_requires_remarks_logs_and_notifies_reporter(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
    monkeypatch,
):
    from app.routers import tasks as tasks_router

    reporter = _current_user(client, auth_headers)
    assignee = _current_user(client, manager_headers)
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=assignee["id"],
        reporting_to=reporter["id"],
        allow_deligate=1,
    )
    captured_emails: list[tuple[str, str, str | None]] = []

    def fake_send_assignment_status_email(db, *, recipient, task, actor_name, event_type, remarks=None, delegated_to_name=None):
        captured_emails.append((event_type, recipient.email if recipient else "", remarks))
        return True

    monkeypatch.setattr(
        tasks_router.task_notification_mail_service,
        "send_assignment_status_email",
        fake_send_assignment_status_email,
    )

    empty_resp = client.post(
        f"/api/tasks/{task['id']}/assignment/reject",
        json={"remarks": "  "},
        headers=manager_headers,
    )
    assert empty_resp.status_code == 400

    response = client.post(
        f"/api/tasks/{task['id']}/assignment/reject",
        json={"remarks": "Need clearer requirements"},
        headers=manager_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["assignment_status"] == 2

    logs_resp = client.get(f"/api/tasks/{task['id']}/assignment/logs", headers=auth_headers)
    assert any(log["action"] == 2 and log["remarks"] == "Need clearer requirements" for log in logs_resp.json())

    notifications_resp = client.get("/api/notifications", headers=auth_headers)
    assert any(
        n["type"] == "TASK_REJECTED" and n.get("data", {}).get("task_id") == task["id"]
        for n in notifications_resp.json()["items"]
    )
    assert ("rejected", reporter["email"], "Need clearer requirements") in captured_emails


def test_delegate_assignment_reassigns_logs_and_notifies_both_users(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
    monkeypatch,
):
    from app.routers import tasks as tasks_router

    reporter = _current_user(client, auth_headers)
    current_assignee = _current_user(client, manager_headers)
    delegate_headers = _register_and_login(
        client,
        email=f"delegate-{uuid4().hex[:8]}@lightidea.dev",
        password="DelegatePass123!",
        name="Delegate User",
    )
    delegate = _current_user(client, delegate_headers)
    _add_project_user(sample_task_data["project_id"], delegate["id"])
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=current_assignee["id"],
        reporting_to=reporter["id"],
    )
    captured_emails: list[tuple[str, str, str | None]] = []
    captured_assignment_emails: list[str] = []

    def fake_send_assignment_status_email(db, *, recipient, task, actor_name, event_type, remarks=None, delegated_to_name=None):
        captured_emails.append((event_type, recipient.email if recipient else "", delegated_to_name))
        return True

    def fake_send_task_assigned_email(recipient_email, task_name, assigned_by, due_date, task_url):
        captured_assignment_emails.append(recipient_email)
        return True

    monkeypatch.setattr(
        tasks_router.task_notification_mail_service,
        "send_assignment_status_email",
        fake_send_assignment_status_email,
    )
    monkeypatch.setattr(tasks_router, "send_task_assigned_email", fake_send_task_assigned_email)

    response = client.post(
        f"/api/tasks/{task['id']}/assignment/delegate",
        json={"to_user_id": delegate["id"], "remarks": "Better fit for this work"},
        headers=manager_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["assigned_to"] == delegate["id"]
    assert response.json()["assignment_status"] == 0

    logs_resp = client.get(f"/api/tasks/{task['id']}/assignment/logs", headers=auth_headers)
    assert any(log["action"] == 3 and log["to_user_id"] == delegate["id"] for log in logs_resp.json())

    reporter_notifications = client.get("/api/notifications", headers=auth_headers).json()["items"]
    delegate_notifications = client.get("/api/notifications", headers=delegate_headers).json()["items"]
    assert any(n["type"] == "TASK_DELEGATED" and n.get("data", {}).get("task_id") == task["id"] for n in reporter_notifications)
    assert any(n["type"] == "TASK_ASSIGNED" and n.get("data", {}).get("task_id") == task["id"] for n in delegate_notifications)
    assert ("delegated", reporter["email"], "Delegate User") in captured_emails
    assert delegate["email"] in captured_assignment_emails


def test_delegate_assignment_is_allowed_after_accept(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    reporter = _current_user(client, auth_headers)
    delegate = _current_user(client, manager_headers)
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=reporter["id"],
        reporting_to=reporter["id"],
        allow_deligate=1,
    )

    accept_response = client.post(f"/api/tasks/{task['id']}/assignment/accept", headers=auth_headers)
    assert accept_response.status_code == 200, accept_response.text
    assert accept_response.json()["assignment_status"] == 1

    delegate_response = client.post(
        f"/api/tasks/{task['id']}/assignment/delegate",
        json={"to_user_id": delegate["id"], "remarks": "Handing off after acceptance"},
        headers=auth_headers,
    )
    assert delegate_response.status_code == 200, delegate_response.text
    assert delegate_response.json()["assigned_to"] == delegate["id"]
    assert delegate_response.json()["assignment_status"] == 0


def test_non_assignee_cannot_act_on_assignment(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    reporter = _current_user(client, auth_headers)
    non_assignee = _current_user(client, manager_headers)
    _add_project_user(sample_task_data["project_id"], non_assignee["id"])
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=reporter["id"],
        reporting_to=reporter["id"],
    )

    response = client.post(f"/api/tasks/{task['id']}/assignment/accept", headers=manager_headers)
    assert response.status_code == 403


def test_task_dependencies_can_be_created_listed_and_deleted(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    predecessor = client.post(
        "/api/tasks/",
        json={**sample_task_data, "name": f"Dependency A {uuid4().hex[:6]}"},
        headers=auth_headers,
    )
    assert predecessor.status_code in (200, 201), predecessor.text

    successor = client.post(
        "/api/tasks/",
        json={**sample_task_data, "name": f"Dependency B {uuid4().hex[:6]}"},
        headers=auth_headers,
    )
    assert successor.status_code in (200, 201), successor.text

    create_dep = client.post(
        f"/api/tasks/{successor.json()['id']}/dependencies?predecessor_id={predecessor.json()['id']}",
        headers=auth_headers,
    )
    assert create_dep.status_code == 201, create_dep.text

    list_dep = client.get(f"/api/tasks/{successor.json()['id']}/dependencies", headers=auth_headers)
    assert list_dep.status_code == 200, list_dep.text
    assert any(
        item["predecessor_id"] == predecessor.json()["id"]
        for item in list_dep.json()["blockers"]
    )

    delete_dep = client.delete(
        f"/api/tasks/{successor.json()['id']}/dependencies?predecessor_id={predecessor.json()['id']}",
        headers=auth_headers,
    )
    assert delete_dep.status_code == 204, delete_dep.text

def _create_group_records(client: TestClient, headers: dict, project_id: int, suffix: str) -> dict:
    milestone_resp = client.post(
        "/api/milestones",
        json={"project_id": project_id, "name": f"Milestone {suffix}", "status": 1},
        headers=headers,
    )
    assert milestone_resp.status_code in (200, 201), milestone_resp.text

    sprint_resp = client.post(
        "/api/sprints",
        json={"project_id": project_id, "name": f"Sprint {suffix}", "status": 1},
        headers=headers,
    )
    assert sprint_resp.status_code in (200, 201), sprint_resp.text

    epic_resp = client.post(
        "/api/epics",
        json={"project_id": project_id, "name": f"Epic {suffix}", "status": "active"},
        headers=headers,
    )
    assert epic_resp.status_code in (200, 201), epic_resp.text

    return {
        "milestone": milestone_resp.json(),
        "sprint": sprint_resp.json(),
        "epic": epic_resp.json(),
    }


def test_grouped_tasks_returns_sections_and_general(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    suffix = uuid4().hex[:8]
    project_id = sample_task_data["project_id"]
    records = _create_group_records(client, auth_headers, project_id, suffix)

    payloads = [
        {
            **sample_task_data,
            "name": f"Milestone task {suffix}",
            "milestone_id": records["milestone"]["id"],
        },
        {
            **sample_task_data,
            "name": f"Sprint task {suffix}",
            "sprint_id": records["sprint"]["id"],
        },
        {
            **sample_task_data,
            "name": f"Epic task {suffix}",
            "epic_id": records["epic"]["id"],
        },
        {
            **sample_task_data,
            "name": f"General task {suffix}",
        },
    ]
    for payload in payloads:
        response = client.post("/api/tasks/", json=payload, headers=auth_headers)
        assert response.status_code in (200, 201), response.text

    for group_by, expected_label in [
        ("milestone", records["milestone"]["name"]),
        ("sprint", records["sprint"]["name"]),
        ("epic", records["epic"]["name"]),
    ]:
        response = client.get(
            f"/api/tasks/grouped?group_by={group_by}&project_id={project_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        data = response.json()
        labels = [group["label"] for group in data["groups"]]
        assert expected_label in labels
        assert labels[-1] == "General"
        assert data["total"] == 4


def test_grouped_tasks_filters_search_and_sorts_inside_groups(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    suffix = uuid4().hex[:8]
    project_id = sample_task_data["project_id"]
    records = _create_group_records(client, auth_headers, project_id, suffix)
    sprint_id = records["sprint"]["id"]

    for name in [f"Zulu grouped {suffix}", f"Alpha grouped {suffix}", f"Beta other {suffix}"]:
        response = client.post(
            "/api/tasks/",
            json={**sample_task_data, "name": name, "sprint_id": sprint_id},
            headers=auth_headers,
        )
        assert response.status_code in (200, 201), response.text

    response = client.get(
        f"/api/tasks/grouped?group_by=sprint&project_id={project_id}&search=grouped&sort_by=name&sort_order=asc",
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    groups = response.json()["groups"]
    sprint_group = next(group for group in groups if group["key"] == str(sprint_id))
    assert [item["name"] for item in sprint_group["items"]] == [
        f"Alpha grouped {suffix}",
        f"Zulu grouped {suffix}",
    ]


def test_non_admin_grouped_tasks_shows_only_assigned_tasks(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee_headers = _register_and_login(
        client,
        email=f"dashboard-employee-{uuid4().hex[:8]}@lightidea.dev",
        password="EmployeePass123!",
        name="Dashboard Employee",
    )
    employee = _current_user(client, employee_headers)
    manager = _current_user(client, manager_headers)
    suffix = uuid4().hex[:8]
    project_id = sample_task_data["project_id"]
    records = _create_group_records(client, auth_headers, project_id, suffix)
    sprint_id = records["sprint"]["id"]

    employee_task = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee grouped {suffix}",
        description="Grouped task for employee",
        assigned_to=employee["id"],
        project_id=project_id,
    )
    manager_task = _create_dashboard_task(
        client,
        auth_headers,
        {**sample_task_data, "sprint_id": sprint_id},
        name=f"Manager grouped {suffix}",
        description="Grouped task for manager",
        assigned_to=manager["id"],
        project_id=project_id,
    )

    update_employee = client.put(
        f"/api/tasks/{employee_task['id']}",
        json={"sprint_id": sprint_id},
        headers=auth_headers,
    )
    assert update_employee.status_code == 200, update_employee.text

    response = client.get(
        f"/api/tasks/grouped?group_by=sprint&project_id={project_id}&search={suffix}",
        headers=manager_headers,
    )
    assert response.status_code == 200, response.text
    grouped_ids = {
        item["id"]
        for group in response.json()["groups"]
        for item in group["items"]
    }
    assert manager_task["id"] in grouped_ids
    assert employee_task["id"] not in grouped_ids


def test_task_epic_uuid_create_update_and_filter(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
):
    suffix = uuid4().hex[:8]
    project_id = sample_task_data["project_id"]
    first_epic = _create_group_records(client, auth_headers, project_id, f"{suffix}-first")["epic"]
    second_epic = _create_group_records(client, auth_headers, project_id, f"{suffix}-second")["epic"]

    create_resp = client.post(
        "/api/tasks/",
        json={**sample_task_data, "name": f"Epic linked task {suffix}", "epic_id": first_epic["id"]},
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    task = create_resp.json()
    assert task["epic_id"] == first_epic["id"]
    assert task["epic_name"] == first_epic["name"]

    list_resp = client.get(
        f"/api/tasks/?project_id={project_id}&epic_id={first_epic['id']}",
        headers=auth_headers,
    )
    assert list_resp.status_code == 200, list_resp.text
    assert [item["id"] for item in list_resp.json()["items"]] == [task["id"]]

    update_resp = client.put(
        f"/api/tasks/{task['id']}",
        json={"epic_id": second_epic["id"]},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["epic_id"] == second_epic["id"]
    assert update_resp.json()["epic_name"] == second_epic["name"]


def test_personal_dashboard_employee_sees_only_own_current_and_pending_tasks(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee_headers = _register_and_login(
        client,
        email=f"dashboard-employee-{uuid4().hex[:8]}@lightidea.dev",
        password="EmployeePass123!",
        name="Dashboard Employee",
    )
    employee = _current_user(client, employee_headers)
    manager = _current_user(client, manager_headers)
    suffix = uuid4().hex[:8]

    own_current = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee current {suffix}",
        description="Employee accepted task",
        assigned_to=employee["id"],
        assignment_status=ASSIGNMENT_ACCEPTED,
    )
    own_pending = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee pending {suffix}",
        description="Employee pending task",
        assigned_to=employee["id"],
        assignment_status=ASSIGNMENT_PENDING,
    )
    unassigned = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee hidden unassigned {suffix}",
        description="Unassigned should not show to employee",
        assigned_to=None,
    )
    other_user_task = _create_dashboard_task(
        client,
        auth_headers,
        sample_task_data,
        name=f"Employee hidden other user {suffix}",
        description="Other user's task should not show to employee",
        assigned_to=manager["id"],
        assignment_status=ASSIGNMENT_PENDING,
    )

    response = client.get(f"/api/dashboard/personal?search={suffix}", headers=employee_headers)
    assert response.status_code == 200, response.text
    data = response.json()
    ongoing_ids = {task["id"] for task in data["ongoing_tasks"]}
    pending_ids = {task["id"] for task in data["pending_tasks"]}

    assert str(own_current["id"]) in ongoing_ids
    assert str(own_pending["id"]) in pending_ids
    assert str(unassigned["id"]) not in pending_ids
    assert str(other_user_task["id"]) not in pending_ids


def test_personal_dashboard_org_admin_sees_org_pending_and_unassigned_tasks(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    admin = _current_user(client, auth_headers)
    manager = _current_user(client, manager_headers)
    previous_role = _set_user_role(admin["id"], "Organization Admin", is_admin=1)
    suffix = uuid4().hex[:8]
    try:
        current = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Org admin current {suffix}",
            description="Accepted work for admin",
            assigned_to=admin["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        pending = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Org admin pending assignee {suffix}",
            description="Pending assigned work",
            assigned_to=manager["id"],
            assignment_status=ASSIGNMENT_PENDING,
        )
        unassigned = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Org admin unassigned {suffix}",
            description="Unassigned work",
            assigned_to=None,
        )

        response = client.get(f"/api/dashboard/personal?search={suffix}", headers=auth_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        ongoing_ids = {task["id"] for task in data["ongoing_tasks"]}
        pending_ids = {task["id"] for task in data["pending_tasks"]}

        assert str(current["id"]) in ongoing_ids
        assert str(pending["id"]) in pending_ids
        assert str(unassigned["id"]) in pending_ids
    finally:
        _restore_user_role(admin["id"], previous_role)


def test_personal_dashboard_project_manager_is_limited_to_managed_projects(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee = _current_user(client, auth_headers)
    manager = _current_user(client, manager_headers)
    previous_role = _set_user_role(manager["id"], "Project Manager", is_admin=0)
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    suffix = uuid4().hex[:8]
    peer_project_id = _create_peer_project(sample_task_data["project_id"], employee["id"], suffix)
    try:
        managed_current = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Managed current {suffix}",
            description="Visible managed project task",
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        managed_unassigned = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Managed unassigned {suffix}",
            description="Visible unassigned managed task",
            assigned_to=None,
        )
        outside_task = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Outside project {suffix}",
            description="Hidden outside managed project",
            project_id=peer_project_id,
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )

        response = client.get(f"/api/dashboard/personal?search={suffix}", headers=manager_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        ongoing_ids = {task["id"] for task in data["ongoing_tasks"]}
        pending_ids = {task["id"] for task in data["pending_tasks"]}

        assert str(managed_current["id"]) in ongoing_ids
        assert str(managed_unassigned["id"]) in pending_ids
        assert str(outside_task["id"]) not in ongoing_ids
        assert str(outside_task["id"]) not in pending_ids
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)
        _restore_user_role(manager["id"], previous_role)


def test_personal_dashboard_project_manager_alias_is_limited_to_managed_projects(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee = _current_user(client, auth_headers)
    manager = _current_user(client, manager_headers)
    previous_role = _set_custom_user_role(
        manager["id"],
        role_name="Lead",
        role_slug="lead",
        is_admin_role=0,
        is_admin=0,
    )
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    suffix = uuid4().hex[:8]
    peer_project_id = _create_peer_project(sample_task_data["project_id"], employee["id"], suffix)
    try:
        managed_current = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Alias managed current {suffix}",
            description="Visible managed project task",
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        managed_unassigned = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Alias managed unassigned {suffix}",
            description="Visible unassigned managed task",
            assigned_to=None,
        )
        outside_task = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Alias outside project {suffix}",
            description="Hidden outside managed project",
            project_id=peer_project_id,
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )

        response = client.get(f"/api/dashboard/personal?search={suffix}", headers=manager_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        ongoing_ids = {task["id"] for task in data["ongoing_tasks"]}
        pending_ids = {task["id"] for task in data["pending_tasks"]}

        assert str(managed_current["id"]) in ongoing_ids
        assert str(managed_unassigned["id"]) in pending_ids
        assert str(outside_task["id"]) not in ongoing_ids
        assert str(outside_task["id"]) not in pending_ids
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)
        _restore_user_role(manager["id"], previous_role)


def test_alias_org_admin_can_get_and_update_task_without_project_membership(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    alias_admin = _current_user(client, manager_headers)
    previous_role = _set_custom_user_role(
        alias_admin["id"],
        role_name="Organization Admin",
        role_slug="organization-admin",
        is_admin_role=0,
        is_admin=0,
    )
    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]
    try:
        get_resp = client.get(f"/api/tasks/{task_id}", headers=manager_headers)
        assert get_resp.status_code == 200, get_resp.text
        assert get_resp.json()["id"] == task_id

        update_resp = client.put(
            f"/api/tasks/{task_id}",
            json={"name": "Alias Org Admin Updated Task"},
            headers=manager_headers,
        )
        assert update_resp.status_code == 200, update_resp.text
        assert update_resp.json()["name"] == "Alias Org Admin Updated Task"
    finally:
        _restore_user_role(alias_admin["id"], previous_role)


def test_designated_project_manager_receives_project_manager_role_without_membership(
    client: TestClient,
    manager_headers: dict,
    sample_task_data: dict,
):
    manager = _current_user(client, manager_headers)
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    try:
        response = client.get(
            f"/api/project-users/my-role/{sample_task_data['project_id']}",
            headers=manager_headers,
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["role_slug"] == "project-manager"
        assert data["is_admin"] == 1
        assert "manager_dashboards" in data["accessible_pages"]
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)


def test_project_manager_can_get_and_update_task_when_only_designated_on_project(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    manager = _current_user(client, manager_headers)
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    create_resp = client.post("/api/tasks/", json=sample_task_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    task_id = create_resp.json()["id"]
    try:
        get_resp = client.get(f"/api/tasks/{task_id}", headers=manager_headers)
        assert get_resp.status_code == 200, get_resp.text
        assert get_resp.json()["id"] == task_id

        update_resp = client.put(
            f"/api/tasks/{task_id}",
            json={"name": "Project Manager Updated Task"},
            headers=manager_headers,
        )
        assert update_resp.status_code == 200, update_resp.text
        assert update_resp.json()["name"] == "Project Manager Updated Task"
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)


def test_designated_project_manager_dashboard_scopes_to_managed_projects_without_membership(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee = _current_user(client, auth_headers)
    manager = _current_user(client, manager_headers)
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    suffix = uuid4().hex[:8]
    peer_project_id = _create_peer_project(sample_task_data["project_id"], employee["id"], suffix)
    try:
        _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Managed dashboard task {suffix}",
            description="Visible in manager dashboard",
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Outside dashboard task {suffix}",
            description="Should stay outside manager dashboard",
            project_id=peer_project_id,
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )

        response = client.get("/api/dashboard/manager", headers=manager_headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["total_projects"] == 1
        assert data["team_tasks_total"] >= 1
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)


def test_manager_dashboard_project_id_scope_is_explicit_and_access_checked(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
):
    employee = _current_user(client, auth_headers)
    manager = _current_user(client, manager_headers)
    previous_project_manager = _set_project_manager(sample_task_data["project_id"], manager["id"])
    suffix = uuid4().hex[:8]
    outside_project_id = _create_peer_project(sample_task_data["project_id"], employee["id"], suffix)
    try:
        _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Selected project dashboard task {suffix}",
            description="Visible when manager selects this project",
            assigned_to=employee["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )

        selected_response = client.get(
            f"/api/dashboard/manager?project_id={sample_task_data['project_id']}",
            headers=manager_headers,
        )
        assert selected_response.status_code == 200, selected_response.text
        selected_data = selected_response.json()
        assert selected_data["total_projects"] == 1
        assert selected_data["team_tasks_total"] >= 1

        outside_response = client.get(
            f"/api/dashboard/manager?project_id={outside_project_id}",
            headers=manager_headers,
        )
        assert outside_response.status_code == 404, outside_response.text
    finally:
        _restore_project_manager(sample_task_data["project_id"], previous_project_manager)


def test_executive_dashboard_ignores_accidental_project_id_scope_for_org_admin(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
    current_user_data: dict,
):
    suffix = uuid4().hex[:8]
    _create_peer_project(sample_task_data["project_id"], current_user_data["id"], suffix)

    org_response = client.get("/api/dashboard/executive", headers=auth_headers)
    assert org_response.status_code == 200, org_response.text
    scoped_leak_response = client.get(
        f"/api/dashboard/executive?project_id={sample_task_data['project_id']}",
        headers=auth_headers,
    )
    assert scoped_leak_response.status_code == 200, scoped_leak_response.text

    org_summary = org_response.json()["summary"]
    leaked_summary = scoped_leak_response.json()["summary"]
    assert leaked_summary["total_projects"] == org_summary["total_projects"]
    assert leaked_summary["total_projects"] >= 2


def test_personal_dashboard_task_search_matches_description_status_project_and_assignee(
    client: TestClient,
    auth_headers: dict,
    sample_task_data: dict,
    current_user_data: dict,
):
    previous_role = _set_user_role(current_user_data["id"], "Organization Admin", is_admin=1)
    suffix = uuid4().hex[:8]
    status_id = _ensure_task_status("QA Ready", f"qa-ready-{suffix}", current_user_data["organization_id"])
    try:
        described = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Description searchable {suffix}",
            description=f"Contains dashboard-needle-{suffix}",
            assigned_to=current_user_data["id"],
            assignment_status=ASSIGNMENT_ACCEPTED,
        )
        status_matched = _create_dashboard_task(
            client,
            auth_headers,
            sample_task_data,
            name=f"Status searchable {suffix}",
            description="Status search target",
            assigned_to=current_user_data["id"],
            status_id=status_id,
            assignment_status=ASSIGNMENT_ACCEPTED,
        )

        desc_resp = client.get(f"/api/dashboard/personal?search=dashboard-needle-{suffix}", headers=auth_headers)
        assert desc_resp.status_code == 200, desc_resp.text
        assert str(described["id"]) in {task["id"] for task in desc_resp.json()["ongoing_tasks"]}

        status_resp = client.get(f"/api/dashboard/personal?search=qa-ready-{suffix}", headers=auth_headers)
        assert status_resp.status_code == 200, status_resp.text
        assert str(status_matched["id"]) in {task["id"] for task in status_resp.json()["ongoing_tasks"]}

        project_search = described["project_name"].split()[0]
        project_resp = client.get(f"/api/dashboard/personal?search={project_search}", headers=auth_headers)
        assert project_resp.status_code == 200, project_resp.text
        assert str(described["id"]) in {task["id"] for task in project_resp.json()["ongoing_tasks"]}

        assignee_resp = client.get("/api/dashboard/personal?search=Test%20User", headers=auth_headers)
        assert assignee_resp.status_code == 200, assignee_resp.text
        combined_ids = {
            task["id"]
            for task in assignee_resp.json()["ongoing_tasks"] + assignee_resp.json()["pending_tasks"]
        }
        assert str(described["id"]) in combined_ids
    finally:
        _restore_user_role(current_user_data["id"], previous_role)
