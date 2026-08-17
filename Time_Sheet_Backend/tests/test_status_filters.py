"""Focused tests for status-based list filtering."""

from uuid import uuid4

from fastapi.testclient import TestClient


def test_clients_list_can_filter_by_status(client: TestClient, auth_headers: dict):
    suffix = uuid4().hex[:8]

    active_response = client.post(
        "/api/clients",
        headers=auth_headers,
        json={
            "client_id": f"CLIENT-A-{suffix}",
            "name": f"Status Active Client {suffix}",
            "status": 1,
        },
    )
    assert active_response.status_code == 201, active_response.text
    active_client = active_response.json()

    inactive_response = client.post(
        "/api/clients",
        headers=auth_headers,
        json={
            "client_id": f"CLIENT-I-{suffix}",
            "name": f"Status Inactive Client {suffix}",
            "status": 0,
        },
    )
    assert inactive_response.status_code == 201, inactive_response.text
    inactive_client = inactive_response.json()

    active_list = client.get("/api/clients?status=1&page_size=200", headers=auth_headers)
    assert active_list.status_code == 200, active_list.text
    active_ids = {item["id"] for item in active_list.json()["items"]}
    assert active_client["id"] in active_ids
    assert inactive_client["id"] not in active_ids

    inactive_list = client.get("/api/clients?status=0&page_size=200", headers=auth_headers)
    assert inactive_list.status_code == 200, inactive_list.text
    inactive_ids = {item["id"] for item in inactive_list.json()["items"]}
    assert inactive_client["id"] in inactive_ids
    assert active_client["id"] not in inactive_ids


def test_users_list_can_filter_by_status(client: TestClient, auth_headers: dict):
    suffix = uuid4().hex[:8]
    current_user = client.get("/api/users/me", headers=auth_headers).json()

    shared_payload = {
        "role_id": current_user["role_id"],
        "user_roles": current_user["role_id"],
        "department_id": current_user["department_id"],
        "designation": "QA Engineer",
        "employment_type": "full_time",
    }

    active_response = client.post(
        "/api/users",
        headers=auth_headers,
        json={
            **shared_payload,
            "name": f"Active Filter User {suffix}",
            "first_name": "Active",
            "last_name": "Filter User",
            "employee_id_display": f"EMP-A-{suffix.upper()}",
            "email": f"active-filter-{suffix}@test.com",
            "status": 1,
        },
    )
    assert active_response.status_code == 201, active_response.text
    active_user = active_response.json()

    inactive_response = client.post(
        "/api/users",
        headers=auth_headers,
        json={
            **shared_payload,
            "name": f"Inactive Filter User {suffix}",
            "first_name": "Inactive",
            "last_name": "Filter User",
            "employee_id_display": f"EMP-I-{suffix.upper()}",
            "email": f"inactive-filter-{suffix}@test.com",
            "status": 0,
        },
    )
    assert inactive_response.status_code == 201, inactive_response.text
    inactive_user = inactive_response.json()

    active_list = client.get("/api/users?status=1&page_size=500", headers=auth_headers)
    assert active_list.status_code == 200, active_list.text
    active_ids = {item["id"] for item in active_list.json()["items"]}
    assert active_user["id"] in active_ids
    assert inactive_user["id"] not in active_ids

    inactive_list = client.get("/api/users?status=0&page_size=500", headers=auth_headers)
    assert inactive_list.status_code == 200, inactive_list.text
    inactive_ids = {item["id"] for item in inactive_list.json()["items"]}
    assert inactive_user["id"] in inactive_ids
    assert active_user["id"] not in inactive_ids
