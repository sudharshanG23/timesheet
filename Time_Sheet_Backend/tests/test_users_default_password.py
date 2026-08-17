"""Tests for default user password behavior."""

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Role, User
from app.constants import DEFAULT_USER_PASSWORD


def test_create_user_without_password_uses_default(
    client: TestClient,
    auth_headers: dict,
    monkeypatch,
):
    from app.routers import users as users_router

    email = f"default-password-{uuid4().hex[:8]}@test.com"
    current_user = client.get("/api/users/me", headers=auth_headers).json()
    captured: dict[str, object] = {}

    def fake_send_welcome_email(db, *, user, created_by, initial_password, restored=False):
        captured["email"] = user.email
        captured["created_by"] = created_by.id
        captured["initial_password"] = initial_password
        captured["restored"] = restored
        return True

    monkeypatch.setattr(users_router, "_send_welcome_email", fake_send_welcome_email)

    response = client.post(
        "/api/users",
        headers=auth_headers,
        json={
            "name": "Default Password User",
            "first_name": "Default",
            "last_name": "Password User",
            "employee_id_display": f"EMP-{uuid4().hex[:8].upper()}",
            "email": email,
            "role_id": current_user["role_id"],
            "user_roles": current_user["role_id"],
            "department_id": current_user["department_id"],
            "designation": "QA Engineer",
            "employment_type": "full_time",
            "status": 1,
        },
    )

    assert response.status_code == 201, response.text
    assert captured == {
        "email": email,
        "created_by": current_user["id"],
        "initial_password": DEFAULT_USER_PASSWORD,
        "restored": False,
    }

    login_response = client.post(
        "/api/auth/login",
        data={
            "username": email,
            "password": DEFAULT_USER_PASSWORD,
        },
    )

    assert login_response.status_code == 200, login_response.text


def test_create_user_succeeds_with_legacy_role_accessible_pages_shape(
    client: TestClient,
    auth_headers: dict,
    db: Session,
):
    current_user = client.get("/api/users/me", headers=auth_headers).json()
    role = db.query(Role).filter(Role.id == current_user["role_id"]).first()
    assert role is not None

    role.accessible_pages = '{"pages":["home","employees"]}'
    db.commit()

    response = client.post(
        "/api/users",
        headers=auth_headers,
        json={
            "name": "Legacy Pages User",
            "first_name": "Legacy",
            "last_name": "Pages User",
            "employee_id_display": f"EMP-{uuid4().hex[:8].upper()}",
            "email": f"legacy-pages-{uuid4().hex[:8]}@test.com",
            "role_id": current_user["role_id"],
            "user_roles": current_user["role_id"],
            "department_id": current_user["department_id"],
            "designation": "QA Engineer",
            "employment_type": "full_time",
            "status": 1,
        },
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["accessible_pages"] == ["home", "employees"]


def test_create_user_reuses_soft_deleted_user_with_same_email(
    client: TestClient,
    auth_headers: dict,
    db: Session,
):
    email = f"restore-user-{uuid4().hex[:8]}@test.com"
    current_user = client.get("/api/users/me", headers=auth_headers).json()
    create_payload = {
        "name": "Restore Candidate",
        "first_name": "Restore",
        "last_name": "Candidate",
        "employee_id_display": f"EMP-{uuid4().hex[:8].upper()}",
        "email": email,
        "role_id": current_user["role_id"],
        "user_roles": current_user["role_id"],
        "department_id": current_user["department_id"],
        "designation": "QA Engineer",
        "employment_type": "full_time",
        "status": 1,
    }

    first_response = client.post("/api/users", headers=auth_headers, json=create_payload)
    assert first_response.status_code == 201, first_response.text
    first_user = first_response.json()

    delete_response = client.delete(f"/api/users/{first_user['id']}", headers=auth_headers)
    assert delete_response.status_code == 204, delete_response.text

    recreate_payload = {
        **create_payload,
        "name": "Restored User",
        "first_name": "Restored",
        "last_name": "User",
        "designation": "Senior QA Engineer",
    }
    second_response = client.post("/api/users", headers=auth_headers, json=recreate_payload)
    assert second_response.status_code == 201, second_response.text
    restored_user = second_response.json()

    assert restored_user["id"] == first_user["id"]
    assert restored_user["name"] == "Restored User"
    assert restored_user["designation"] == "Senior QA Engineer"

    db.expire_all()
    user_record = db.query(User).filter(User.id == first_user["id"]).first()
    assert user_record is not None
    assert user_record.is_deleted == 0
    assert user_record.deleted_at is None
