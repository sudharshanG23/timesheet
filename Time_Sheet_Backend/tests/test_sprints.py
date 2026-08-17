"""Tests for sprint CRUD and related functionality."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.models import Country, Permission, RolePermission, User
from app.services.permission_service import PermissionService
from conftest import TestingSessionLocal


def _ensure_country_record(code: str = "IND", name: str = "India") -> int:
    db = TestingSessionLocal()
    try:
        country = db.query(Country).filter(Country.id_code == code).first()
        if country is None:
            country = Country(id_code=code, name=name)
            db.add(country)
            db.commit()
            db.refresh(country)
        return int(country.id)
    finally:
        db.close()


def _grant_user_role_permission(email: str, permission_key: str) -> None:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None and user.role_id is not None

        PermissionService(db).ensure_permission_catalog()
        permission = db.query(Permission).filter(Permission.key == permission_key).first()
        assert permission is not None

        existing = (
            db.query(RolePermission)
            .filter(
                RolePermission.organization_id == user.organization_id,
                RolePermission.role_id == user.role_id,
                RolePermission.permission_id == permission.id,
                RolePermission.is_deleted == 0,
            )
            .first()
        )
        if existing is None:
            db.add(RolePermission(
                organization_id=user.organization_id,
                role_id=user.role_id,
                permission_id=permission.id,
                status=1,
                is_deleted=0,
            ))
        db.commit()
    finally:
        db.close()


@pytest.fixture
def sample_project_and_milestone(
    client: TestClient, auth_headers: dict, current_user_data: dict
):
    """Create a sample project with sprint enabled and a milestone."""
    suffix = uuid4().hex[:8]

    client_resp = client.post(
        "/api/clients",
        json={
            "client_id": f"CLIENT-{suffix}",
            "name": f"Test Client {suffix}",
            "country_id": _ensure_country_record(),
        },
        headers=auth_headers,
    )
    assert client_resp.status_code in (200, 201), client_resp.text

    project_type_resp = client.post(
        "/api/project-types",
        json={"name": f"Internal {suffix}"},
        headers=auth_headers,
    )
    assert project_type_resp.status_code in (200, 201), project_type_resp.text

    project_resp = client.post(
        "/api/projects/",
        json={
            "name": f"Test Project {suffix}",
            "code": f"TP-{suffix[:6].upper()}",
            "client_id": client_resp.json()["id"],
            "project_type_id": project_type_resp.json()["id"],
            "project_manager_id": current_user_data["id"],
            "country_code": "IND",
            "description": "A test project",
            "status": 1,
            "settings": {"milestone": 1, "epic": 1, "sprint": 1, "timesheet": 1, "task": 1},
        },
        headers=auth_headers,
    )
    assert project_resp.status_code in (200, 201), project_resp.text

    milestone_resp = client.post(
        "/api/milestones/",
        json={
            "name": f"Test Milestone {suffix}",
            "project_id": project_resp.json()["id"],
            "status": 1,
        },
        headers=auth_headers,
    )
    assert milestone_resp.status_code in (200, 201), milestone_resp.text

    return {
        "project": project_resp.json(),
        "milestone": milestone_resp.json(),
        "client_id": client_resp.json()["id"],
        "project_type_id": project_type_resp.json()["id"],
    }


@pytest.fixture
def sample_second_project(
    client: TestClient, auth_headers: dict, current_user_data: dict, sample_project_and_milestone: dict
):
    """Create a second sample project with sprint enabled."""
    suffix = uuid4().hex[:8]
    project_resp = client.post(
        "/api/projects/",
        json={
            "name": f"Test Second Project {suffix}",
            "code": f"TSP-{suffix[:6].upper()}",
            "client_id": sample_project_and_milestone["client_id"],
            "project_type_id": sample_project_and_milestone["project_type_id"],
            "project_manager_id": current_user_data["id"],
            "country_code": "IND",
            "description": "A second test project",
            "status": 1,
            "settings": {"milestone": 1, "epic": 1, "sprint": 1, "timesheet": 1, "task": 1},
        },
        headers=auth_headers,
    )
    assert project_resp.status_code in (200, 201), project_resp.text
    return project_resp.json()


def test_sprint_creation_and_activity_log(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-001: Verify Project Manager can create a sprint with milestone filtering and activity log."""
    project = sample_project_and_milestone["project"]
    milestone = sample_project_and_milestone["milestone"]

    sprint_data = {
        "name": "Sprint 1",
        "goal": "First sprint goal",
        "start_date": "2025-01-01",
        "end_date": "2025-01-15",
        "status": 1,
        "project_id": project["id"],
        "milestone_id": milestone["id"],
    }

    create_resp = client.post("/api/sprints/", json=sprint_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    created_sprint = create_resp.json()
    assert created_sprint["name"] == sprint_data["name"]
    assert created_sprint["project_id"] == project["id"]
    assert created_sprint["milestone_id"] == milestone["id"]
    assert "id" in created_sprint

    logs_resp = client.get("/api/activity-logs/logs", headers=auth_headers)
    assert logs_resp.status_code == 200
    log_items = logs_resp.json().get("logs", [])
    assert any(
        item.get("module") == "Sprint" and item.get("action") == "created"
        for item in log_items
    )


def test_sprint_date_validation(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-002: Verify date validation (start after end) fails."""
    project = sample_project_and_milestone["project"]

    invalid_sprint_data = {
        "name": "Invalid Sprint",
        "goal": "Bad dates",
        "start_date": "2025-02-01",
        "end_date": "2025-01-15",
        "status": 1,
        "project_id": project["id"],
    }

    create_resp = client.post("/api/sprints/", json=invalid_sprint_data, headers=auth_headers)
    assert create_resp.status_code == 422, create_resp.text


def test_sprint_name_uniqueness_within_project(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict, sample_second_project: dict
):
    """SPR-E2E-003: Verify name uniqueness within project, allowed across projects."""
    project1 = sample_project_and_milestone["project"]
    project2 = sample_second_project
    sprint_name = "Duplicate Sprint Name"

    sprint1_data = {"name": sprint_name, "goal": "First sprint", "status": 1, "project_id": project1["id"]}
    create1_resp = client.post("/api/sprints/", json=sprint1_data, headers=auth_headers)
    assert create1_resp.status_code in (200, 201), create1_resp.text

    create_dup_resp = client.post("/api/sprints/", json=sprint1_data, headers=auth_headers)
    assert create_dup_resp.status_code == 409, create_dup_resp.text

    sprint2_data = sprint1_data.copy()
    sprint2_data["project_id"] = project2["id"]
    create2_resp = client.post("/api/sprints/", json=sprint2_data, headers=auth_headers)
    assert create2_resp.status_code in (200, 201), create2_resp.text


def test_milestone_filtering_by_project(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict, sample_second_project: dict
):
    """SPR-E2E-004: Verify milestones are filtered by project."""
    project1 = sample_project_and_milestone["project"]

    milestone2_resp = client.post(
        "/api/milestones/",
        json={"name": "Project 2 Milestone", "project_id": sample_second_project["id"], "status": 1},
        headers=auth_headers,
    )
    assert milestone2_resp.status_code in (200, 201), milestone2_resp.text
    milestone2 = milestone2_resp.json()

    invalid_sprint_data = {
        "name": "Sprint with wrong milestone",
        "project_id": project1["id"],
        "milestone_id": milestone2["id"],
        "status": 1,
    }
    create_resp = client.post("/api/sprints/", json=invalid_sprint_data, headers=auth_headers)
    assert create_resp.status_code == 400, create_resp.text


def test_sprint_update_and_status(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-005: Verify sprint editing and status changes."""
    project = sample_project_and_milestone["project"]
    milestone = sample_project_and_milestone["milestone"]

    create_resp = client.post(
        "/api/sprints/",
        json={
            "name": "Original Sprint",
            "goal": "Original goal",
            "start_date": "2025-01-01",
            "end_date": "2025-01-15",
            "status": 0,
            "project_id": project["id"],
            "milestone_id": milestone["id"],
        },
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    sprint_id = create_resp.json()["id"]

    update_data = {"goal": "Updated goal", "end_date": "2025-01-20", "status": 1}
    update_resp = client.put(f"/api/sprints/{sprint_id}", json=update_data, headers=auth_headers)
    assert update_resp.status_code == 200, update_resp.text
    updated_sprint = update_resp.json()
    assert updated_sprint["goal"] == "Updated goal"
    assert updated_sprint["end_date"] == "2025-01-20"
    assert updated_sprint["status"] == 1

    logs_resp = client.get("/api/activity-logs/logs", headers=auth_headers)
    assert logs_resp.status_code == 200
    log_items = logs_resp.json().get("logs", [])
    assert any(
        item.get("module") == "Sprint" and item.get("action") == "updated"
        for item in log_items
    )


def test_sprint_search_and_visibility(
    client: TestClient, auth_headers: dict, manager_headers: dict, current_user_data: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-006: Verify Project User can only see assigned project's sprints."""
    project = sample_project_and_milestone["project"]

    sprint_resp = client.post(
        "/api/sprints/",
        json={"name": "Visible Sprint", "project_id": project["id"], "status": 1},
        headers=auth_headers,
    )
    assert sprint_resp.status_code in (200, 201), sprint_resp.text

    suffix2 = uuid4().hex[:8]
    other_project_resp = client.post(
        "/api/projects/",
        json={
            "name": f"Other Project {suffix2}",
            "code": f"OP-{suffix2[:6].upper()}",
            "client_id": sample_project_and_milestone["client_id"],
            "project_type_id": sample_project_and_milestone["project_type_id"],
            "project_manager_id": current_user_data["id"],
            "country_code": "IND",
            "status": 1,
            "settings": {"sprint": 1},
        },
        headers=auth_headers,
    )
    assert other_project_resp.status_code in (200, 201), other_project_resp.text
    other_project_id = other_project_resp.json()["id"]

    other_sprint_resp = client.post(
        "/api/sprints/",
        json={"name": "Hidden Sprint", "project_id": other_project_id, "status": 1},
        headers=auth_headers,
    )
    assert other_sprint_resp.status_code in (200, 201), other_sprint_resp.text

    manager_me_resp = client.get("/api/users/me", headers=manager_headers)
    assert manager_me_resp.status_code == 200
    manager_id = manager_me_resp.json()["id"]
    _grant_user_role_permission("manager@lightidea.dev", "sprint.view")

    assign_resp = client.post(
        "/api/project-users",
        json={
            "project_id": project["id"],
            "user_id": manager_id,
            "role_key": "employee",
            "reporting_to": current_user_data["id"],
            "status": 1,
        },
        headers=auth_headers,
    )
    assert assign_resp.status_code in (200, 201), assign_resp.text

    manager_list_resp = client.get("/api/sprints/", headers=manager_headers)
    assert manager_list_resp.status_code == 200
    manager_sprint_names = [s["name"] for s in manager_list_resp.json().get("items", [])]
    assert "Visible Sprint" in manager_sprint_names
    assert "Hidden Sprint" not in manager_sprint_names


def test_sprint_feature_disabled(
    client: TestClient, auth_headers: dict, current_user_data: dict
):
    """SPR-E2E-007: Verify sprint operations blocked if feature disabled."""
    suffix = uuid4().hex[:8]

    client_resp = client.post(
        "/api/clients",
        json={
            "client_id": f"CLIENT-{suffix}",
            "name": f"Test Client {suffix}",
            "country_id": _ensure_country_record(),
        },
        headers=auth_headers,
    )
    assert client_resp.status_code in (200, 201), client_resp.text

    project_type_resp = client.post(
        "/api/project-types",
        json={"name": f"Internal {suffix}"},
        headers=auth_headers,
    )
    assert project_type_resp.status_code in (200, 201), project_type_resp.text

    project_resp = client.post(
        "/api/projects/",
        json={
            "name": f"Disabled Sprint Project {suffix}",
            "code": f"DSP-{suffix[:6].upper()}",
            "client_id": client_resp.json()["id"],
            "project_type_id": project_type_resp.json()["id"],
            "project_manager_id": current_user_data["id"],
            "country_code": "IND",
            "status": 1,
            "settings": {"sprint": 0},
        },
        headers=auth_headers,
    )
    assert project_resp.status_code in (200, 201), project_resp.text
    project_id = project_resp.json()["id"]

    sprint_resp = client.post(
        "/api/sprints/",
        json={"name": "Should Not Create", "project_id": project_id, "status": 1},
        headers=auth_headers,
    )
    assert sprint_resp.status_code == 403, sprint_resp.text


def test_sprint_permissions(
    client: TestClient, auth_headers: dict, manager_headers: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-008: Verify users without permissions can't manage sprints."""
    project = sample_project_and_milestone["project"]

    create_resp = client.post(
        "/api/sprints/",
        json={"name": "Test Sprint", "project_id": project["id"], "status": 1},
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    sprint_id = create_resp.json()["id"]

    manager_create_resp = client.post(
        "/api/sprints/",
        json={"name": "Manager Sprint", "project_id": project["id"], "status": 1},
        headers=manager_headers,
    )
    assert manager_create_resp.status_code in (401, 403), manager_create_resp.text

    manager_update_resp = client.put(
        f"/api/sprints/{sprint_id}",
        json={"name": "Updated by Manager"},
        headers=manager_headers,
    )
    assert manager_update_resp.status_code in (401, 403), manager_update_resp.text

    manager_delete_resp = client.delete(f"/api/sprints/{sprint_id}", headers=manager_headers)
    assert manager_delete_resp.status_code in (401, 403), manager_delete_resp.text


def test_sprint_soft_delete(
    client: TestClient, auth_headers: dict, sample_project_and_milestone: dict
):
    """SPR-E2E-009: Verify sprint soft delete with activity log."""
    project = sample_project_and_milestone["project"]

    create_resp = client.post(
        "/api/sprints/",
        json={"name": "To Delete", "project_id": project["id"], "status": 1},
        headers=auth_headers,
    )
    assert create_resp.status_code in (200, 201), create_resp.text
    sprint_id = create_resp.json()["id"]

    delete_resp = client.delete(f"/api/sprints/{sprint_id}", headers=auth_headers)
    assert delete_resp.status_code in (200, 204), delete_resp.text

    list_resp = client.get("/api/sprints/", headers=auth_headers)
    assert list_resp.status_code == 200
    sprint_names = [s["name"] for s in list_resp.json().get("items", [])]
    assert "To Delete" not in sprint_names

    logs_resp = client.get("/api/activity-logs/logs", headers=auth_headers)
    assert logs_resp.status_code == 200
    log_items = logs_resp.json().get("logs", [])
    assert any(
        item.get("module") == "Sprint" and item.get("action") == "deleted"
        for item in log_items
    )
