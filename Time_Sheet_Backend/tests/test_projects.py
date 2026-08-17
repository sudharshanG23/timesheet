"""Tests for project CRUD operations."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def sample_project_data(client: TestClient, auth_headers: dict, current_user_data: dict):
    suffix = uuid4().hex[:8]

    client_resp = client.post(
        "/api/clients",
        json={
            "client_id": f"CLIENT-{suffix}",
            "name": f"Test Client {suffix}",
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

    return {
        "name": f"Test Project {suffix}",
        "code": f"TP-{suffix[:6].upper()}",
        "client_id": client_resp.json()["id"],
        "project_type_id": project_type_resp.json()["id"],
        "project_manager_id": current_user_data["id"],
        "description": "A test project",
        "status": 1,
        "settings": {"milestone": 1, "epic": 1, "sprint": 1, "timesheet": 1, "task": 1},
    }


def test_list_projects(client: TestClient, auth_headers: dict):
    """Test listing projects."""
    response = client.get("/api/projects/", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, dict)
    assert "items" in data
    assert isinstance(data["items"], list)


def test_create_project(client: TestClient, auth_headers: dict, sample_project_data: dict):
    """Test creating a project."""
    response = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert response.status_code in (200, 201), response.text
    data = response.json()
    assert data["name"] == sample_project_data["name"]
    assert "id" in data


def test_get_project_by_id(client: TestClient, auth_headers: dict, sample_project_data: dict):
    """Test getting a project by ID."""
    create_resp = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]

    response = client.get(f"/api/projects/{project_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == project_id


def test_update_project(client: TestClient, auth_headers: dict, sample_project_data: dict):
    """Test updating a project."""
    create_resp = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]

    update_resp = client.put(
        f"/api/projects/{project_id}",
        json={"name": f"{sample_project_data['name']} Updated"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"].endswith("Updated")


def test_delete_project(client: TestClient, auth_headers: dict, sample_project_data: dict):
    """Test deleting a project."""
    create_resp = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]

    delete_resp = client.delete(f"/api/projects/{project_id}", headers=auth_headers)
    assert delete_resp.status_code in (200, 204)


def test_project_not_found(client: TestClient, auth_headers: dict):
    """Test 404 for non-existent project."""
    response = client.get("/api/projects/999999", headers=auth_headers)
    assert response.status_code == 404


def test_project_phases(client: TestClient, auth_headers: dict, sample_project_data: dict):
    """Test project phases endpoint."""
    create_resp = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]

    response = client.get(f"/api/project-structure/projects/{project_id}/phases", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_project_members_endpoint_returns_manager_and_assigned_members(
    client: TestClient,
    auth_headers: dict,
    current_user_data: dict,
    sample_project_data: dict,
):
    """Project members endpoint should return a stable array payload for the UI modal."""
    create_resp = client.post("/api/projects/", json=sample_project_data, headers=auth_headers)
    assert create_resp.status_code in (200, 201), create_resp.text
    project_id = create_resp.json()["id"]

    suffix = uuid4().hex[:8]
    member_email = f"project-member-{suffix}@lightidea.dev"
    member_password = "MemberPass123!"

    register_resp = client.post(
        "/api/auth/register",
        json={
            "name": f"Project Member {suffix}",
            "full_name": f"Project Member {suffix}",
            "email": member_email,
            "password": member_password,
            "confirm_password": member_password,
            "organization_id": current_user_data["organization_id"],
        },
    )
    assert register_resp.status_code == 201, register_resp.text
    member_headers = {"Authorization": f"Bearer {register_resp.json()['access_token']}"}
    member_resp = client.get("/api/users/me", headers=member_headers)
    assert member_resp.status_code == 200, member_resp.text
    member_id = member_resp.json()["id"]

    assign_resp = client.post(
        "/api/project-users",
        json={
            "project_id": project_id,
            "user_id": member_id,
                "role_key": "employee",
            "reporting_to": current_user_data["id"],
            "status": 1,
        },
        headers=auth_headers,
    )
    assert assign_resp.status_code == 200, assign_resp.text

    response = client.get(f"/api/projects/{project_id}/members", headers=auth_headers)
    assert response.status_code == 200, response.text

    payload = response.json()
    assert isinstance(payload, list)
    assert len(payload) >= 2

    names = {member["full_name"] for member in payload}
    assert current_user_data["name"] in names
    assert f"Project Member {suffix}" in names

    added_member = next(member for member in payload if member["full_name"] == f"Project Member {suffix}")
    assert added_member["role"] == "Employee"
    assert "email" in added_member
