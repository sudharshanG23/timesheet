"""Tests for project invitation endpoints and invite-aware auth flows."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func

from app.models import Organization, ProjectInvite, ProjectUser, Role, User
from app.routers.auth import _create_or_get_microsoft_user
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


def _extract_invitation_code(invite_url: str) -> str:
    return urlparse(invite_url).path.rstrip("/").split("/")[-1]


def _register_user(client: TestClient, *, email: str, password: str, name: str = "Test User", organization_id: int | None = None):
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


def _create_secondary_organization(name: str) -> Organization:
    with direct_db_session() as db:
        organization = Organization(
            name=name,
            slug=f"{name.lower().replace(' ', '-')}-{_unique_suffix()}",
            status=1,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(organization)
        db.commit()
        db.refresh(organization)
        return organization


def _create_admin_context(client: TestClient) -> dict[str, int | str | dict[str, str]]:
    suffix = _unique_suffix()
    email = f"admin-{suffix}@lightidea.dev"
    password = "AdminPass123!"
    _register_user(client, email=email, password=password, name="Invite Admin")
    admin_user = _promote_user_to_admin(email)
    headers = _login_headers(client, email=email, password=password)

    me_response = client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200, me_response.text
    current_user = me_response.json()

    client_response = client.post(
        "/api/clients",
        json={
            "client_id": f"CLIENT-{suffix}",
            "name": f"Invite Client {suffix}",
        },
        headers=headers,
    )
    assert client_response.status_code in (200, 201), client_response.text

    project_type_response = client.post(
        "/api/project-types",
        json={"name": f"Invite Type {suffix}"},
        headers=headers,
    )
    assert project_type_response.status_code in (200, 201), project_type_response.text

    project_response = client.post(
        "/api/projects/",
        json={
            "name": f"Invite Project {suffix}",
            "code": f"INV-{suffix[:6].upper()}",
            "client_id": client_response.json()["id"],
            "project_type_id": project_type_response.json()["id"],
            "project_manager_id": current_user["id"],
            "description": "Invitation flow test project",
            "status": 1,
        },
        headers=headers,
    )
    assert project_response.status_code in (200, 201), project_response.text

    return {
        "admin_email": email,
        "admin_password": password,
        "headers": headers,
        "organization_id": int(admin_user.organization_id),
        "admin_user_id": int(current_user["id"]),
        "role_id": int(admin_user.role_id),
        "project_id": int(project_response.json()["id"]),
    }


def _capture_invite_emails(monkeypatch):
    from app.routers import project_invites as project_invites_router

    captured: list[dict] = []

    def fake_send_project_invite_email(**kwargs):
        captured.append(kwargs)
        return True

    monkeypatch.setattr(
        project_invites_router.outlook_graph_mail_service,
        "send_project_invite_email",
        fake_send_project_invite_email,
    )
    return captured


def _create_project_invite(
    client: TestClient,
    admin_context: dict[str, int | str | dict[str, str]],
    monkeypatch,
    *,
    email: str,
    role_key: str = "employee",
    reporting_to: int | None = None,
):
    captured = _capture_invite_emails(monkeypatch)
    resolved_reporting_to = reporting_to
    if resolved_reporting_to is None and role_key == "employee":
        resolved_reporting_to = int(admin_context["admin_user_id"])
    response = client.post(
        "/api/project-invites",
        json={
            "email": email,
            "project_id": admin_context["project_id"],
            "role_key": role_key,
            "reporting_to": resolved_reporting_to,
        },
        headers=admin_context["headers"],
    )
    return response, captured


def test_create_project_invite_lowercases_email_and_lists_pending(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    email = f"Invited-{_unique_suffix()}@Example.COM"

    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=email)

    assert response.status_code == 201, response.text
    data = response.json()
    assert data["email"] == email.lower()
    assert data["status"] == "pending"
    assert data["role_name"] == "Employee"
    assert data["email_sent"] is True
    assert len(captured) == 1
    assert captured[0]["recipient_email"] == email.lower()
    assert captured[0]["project_name"].startswith("Invite Project ")

    list_response = client.get("/api/project-invites?status=pending", headers=admin_context["headers"])
    assert list_response.status_code == 200, list_response.text
    items = list_response.json()["items"]
    assert any(item["email"] == email.lower() for item in items)


def test_create_project_invite_rejects_duplicate_pending(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    email = f"duplicate-{_unique_suffix()}@lightidea.dev"

    first_response, _ = _create_project_invite(client, admin_context, monkeypatch, email=email)
    assert first_response.status_code == 201, first_response.text

    second_response, _ = _create_project_invite(client, admin_context, monkeypatch, email=email)
    assert second_response.status_code == 409
    assert "pending invitation" in second_response.json()["detail"].lower()


def test_create_project_invite_rejects_existing_membership(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    invitee_email = f"member-{_unique_suffix()}@lightidea.dev"
    invitee_password = "MemberPass123!"

    _register_user(client, email=invitee_email, password=invitee_password, name="Existing Member")

    with direct_db_session() as db:
        invitee = db.query(User).filter(User.email == invitee_email).first()
        assert invitee is not None
        membership = ProjectUser(
            organization_id=invitee.organization_id,
            project_id=admin_context["project_id"],
            user_id=invitee.id,
            role_id=admin_context["role_id"],
            status=1,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(membership)
        db.commit()

    response, _ = _create_project_invite(client, admin_context, monkeypatch, email=invitee_email)
    assert response.status_code == 409
    assert "already assigned" in response.json()["detail"].lower()


def test_project_invite_create_requires_admin(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    suffix = _unique_suffix()
    email = f"user-{suffix}@lightidea.dev"
    password = "UserPass123!"
    _register_user(client, email=email, password=password, name="Regular User")
    headers = _login_headers(client, email=email, password=password)

    captured = _capture_invite_emails(monkeypatch)
    response = client.post(
        "/api/project-invites",
        json={
            "email": f"invite-{suffix}@lightidea.dev",
            "project_id": admin_context["project_id"],
            "role_key": "employee",
        },
        headers=headers,
    )
    assert response.status_code == 403
    assert captured == []


def test_project_invite_public_lookup_marks_expired(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    email = f"expired-{_unique_suffix()}@lightidea.dev"

    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=email)
    assert response.status_code == 201, response.text
    code = _extract_invitation_code(captured[0]["invite_url"])

    with direct_db_session() as db:
        invite = db.query(ProjectInvite).filter(func.lower(ProjectInvite.email) == email.lower()).first()
        assert invite is not None
        invite.expire_date = datetime.utcnow() - timedelta(days=1)
        invite.status = "pending"
        invite.updated_at = datetime.utcnow()
        db.commit()

    lookup_response = client.get(f"/api/project-invites/{code}")
    assert lookup_response.status_code == 200, lookup_response.text
    assert lookup_response.json()["status"] == "expired"
    assert lookup_response.json()["has_existing_account"] is False

    with direct_db_session() as db:
        invite = db.query(ProjectInvite).filter(func.lower(ProjectInvite.email) == email.lower()).first()
        assert invite is not None
        assert invite.status == "expired"


def test_accept_project_invite_creates_membership_and_removes_invite(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    invitee_email = f"accept-{_unique_suffix()}@lightidea.dev"
    invitee_password = "AcceptPass123!"

    _register_user(client, email=invitee_email, password=invitee_password, name="Accepted User")
    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=invitee_email)
    assert response.status_code == 201, response.text
    code = _extract_invitation_code(captured[0]["invite_url"])

    invitee_headers = _login_headers(client, email=invitee_email, password=invitee_password)

    first_accept = client.post(
        "/api/project-invites/accept",
        json={"invitation_code": code},
        headers=invitee_headers,
    )
    assert first_accept.status_code == 200, first_accept.text
    assert first_accept.json()["invite_status"] == "accepted"

    with direct_db_session() as db:
        invitee = db.query(User).filter(User.email == invitee_email).first()
        assert invitee is not None
        membership_count = (
            db.query(ProjectUser)
            .filter(
                ProjectUser.project_id == admin_context["project_id"],
                ProjectUser.user_id == invitee.id,
                ProjectUser.is_deleted == 0,
            )
            .count()
        )
        membership = (
            db.query(ProjectUser)
            .filter(
                ProjectUser.project_id == admin_context["project_id"],
                ProjectUser.user_id == invitee.id,
                ProjectUser.is_deleted == 0,
            )
            .first()
        )
        invite = db.query(ProjectInvite).filter(ProjectInvite.email == invitee_email).first()
        assert membership_count == 1
        assert membership is not None
        assert membership.reporting_to == int(admin_context["admin_user_id"])
        assert invite is None


def test_create_project_invite_requires_reporting_to_for_project_user(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    email = f"invite-required-{_unique_suffix()}@lightidea.dev"

    captured = _capture_invite_emails(monkeypatch)
    response = client.post(
        "/api/project-invites",
        json={
            "email": email,
            "project_id": admin_context["project_id"],
            "role_key": "employee",
        },
        headers=admin_context["headers"],
    )

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Reporting To is required for Employee memberships"
    assert captured == []


def test_accept_project_invite_requires_matching_email(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    invited_email = f"invited-{_unique_suffix()}@lightidea.dev"
    other_email = f"other-{_unique_suffix()}@lightidea.dev"
    other_password = "OtherPass123!"

    _register_user(client, email=other_email, password=other_password, name="Other User")
    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=invited_email)
    assert response.status_code == 201, response.text
    code = _extract_invitation_code(captured[0]["invite_url"])

    other_headers = _login_headers(client, email=other_email, password=other_password)
    accept_response = client.post(
        "/api/project-invites/accept",
        json={"invitation_code": code},
        headers=other_headers,
    )
    assert accept_response.status_code == 403
    assert "does not match" in accept_response.json()["detail"].lower()


def test_register_with_project_invite_uses_invite_organization(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    alternate_org = _create_secondary_organization("Alternate Invite Org")
    invited_email = f"register-{_unique_suffix()}@lightidea.dev"

    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=invited_email)
    assert response.status_code == 201, response.text
    code = _extract_invitation_code(captured[0]["invite_url"])

    register_response = client.post(
        "/api/auth/register",
        json={
            "name": "Invited Registration User",
            "email": invited_email,
            "password": "RegisterPass123!",
            "confirm_password": "RegisterPass123!",
            "organization_id": alternate_org.id,
            "project_invitation_code": code,
        },
    )
    assert register_response.status_code == 201, register_response.text
    assert "access_token" in register_response.json()

    with direct_db_session() as db:
        user = db.query(User).filter(User.email == invited_email).first()
        assert user is not None
        assert user.organization_id == admin_context["organization_id"]
        assert user.organization_id != alternate_org.id

    lookup_response = client.get(f"/api/project-invites/{code}")
    assert lookup_response.status_code == 200, lookup_response.text
    assert lookup_response.json()["has_existing_account"] is True


def test_microsoft_invite_flow_creates_user_in_invited_org_and_checks_email(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    invited_email = f"microsoft-{_unique_suffix()}@lightidea.dev"

    response, captured = _create_project_invite(client, admin_context, monkeypatch, email=invited_email)
    assert response.status_code == 201, response.text
    code = _extract_invitation_code(captured[0]["invite_url"])
    next_path = f"/invite/project/{code}"

    with direct_db_session() as db:
        user = _create_or_get_microsoft_user(
            db,
            {
                "displayName": "Microsoft Invite User",
                "givenName": "Microsoft",
                "surname": "User",
                "mail": invited_email,
            },
            "graph-access-token",
            next_path,
        )
        assert user.organization_id == admin_context["organization_id"]
        assert user.email == invited_email
        assert int(user.is_sso_user or 0) == 1

    with direct_db_session() as db:
        with pytest.raises(HTTPException) as exc_info:
            _create_or_get_microsoft_user(
                db,
                {
                    "displayName": "Wrong Microsoft User",
                    "mail": f"wrong-{_unique_suffix()}@lightidea.dev",
                },
                "graph-access-token",
                next_path,
            )

    assert exc_info.value.status_code == 400
    assert "does not match" in str(exc_info.value.detail).lower()


def test_delete_project_invite_removes_record(client: TestClient, monkeypatch):
    admin_context = _create_admin_context(client)
    email = f"delete-{_unique_suffix()}@lightidea.dev"

    response, _ = _create_project_invite(client, admin_context, monkeypatch, email=email)
    assert response.status_code == 201, response.text
    invite_id = response.json()["id"]

    delete_response = client.delete(f"/api/project-invites/{invite_id}", headers=admin_context["headers"])
    assert delete_response.status_code == 204, delete_response.text

    with direct_db_session() as db:
        invite = db.query(ProjectInvite).filter(ProjectInvite.id == invite_id).first()
        assert invite is None
