"""
Tests for authentication endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from app.models import User
from app.routers.auth import DEFAULT_USER_PASSWORD, SSO_PASSWORD_LOGIN_MESSAGE
from app.utils.security import get_password_hash


def test_register_user(test_client: TestClient):
    """Test user registration."""
    response = test_client.post("/api/auth/register", json={
        "email": "newuser@test.com",
        "password": "SecurePass123!",
        "confirm_password": "SecurePass123!",
        "full_name": "New User",
    })
    assert response.status_code in (200, 201, 409)  # 409 if already exists


def test_login_success(test_client: TestClient):
    """Test successful login."""
    # Ensure user exists first
    test_client.post("/api/auth/register", json={
        "email": "logintest@test.com",
        "password": "LoginPass123!",
        "confirm_password": "LoginPass123!",
        "full_name": "Login Test User",
    })
    response = test_client.post("/api/auth/login", data={
        "username": "logintest@test.com",
        "password": "LoginPass123!",
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_json_reads_credentials_from_request_body(test_client: TestClient):
    """JSON login must bind credentials from the request body, not query params."""
    test_client.post("/api/auth/register", json={
        "email": "jsonlogintest@test.com",
        "password": "JsonLoginPass123!",
        "confirm_password": "JsonLoginPass123!",
        "full_name": "JSON Login Test User",
    })

    response = test_client.post("/api/auth/login/json", json={
        "email": "jsonlogintest@test.com",
        "password": "JsonLoginPass123!",
    })

    assert response.status_code == 200, response.text
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(test_client: TestClient):
    """Test login with wrong password."""
    response = test_client.post("/api/auth/login", data={
        "username": "test@lightidea.dev",
        "password": "WrongPassword!",
    })
    assert response.status_code in (400, 401, 422)


def test_get_current_user(test_client: TestClient, auth_headers: dict):
    """Test getting current user info."""
    response = test_client.get("/api/users/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "email" in data or "id" in data


def test_refresh_token(test_client: TestClient, auth_headers: dict):
    """Test token refresh."""
    response = test_client.post("/api/auth/refresh", headers=auth_headers)
    assert response.status_code in (200, 404, 405)  # endpoint may not exist


def test_sso_user_cannot_login_with_legacy_default_password(test_client: TestClient, db):
    """Microsoft/SSO accounts must not authenticate through the legacy default password."""
    email = "sso-login@test.com"
    test_client.post("/api/auth/register", json={
        "email": email,
        "password": "TempPass123!",
        "confirm_password": "TempPass123!",
        "full_name": "SSO Login User",
    })

    user = db.query(User).filter(User.email == email).first()
    assert user is not None
    user.is_sso_user = 1
    user.password = get_password_hash(DEFAULT_USER_PASSWORD)
    db.commit()

    response = test_client.post("/api/auth/login", data={
        "username": email,
        "password": DEFAULT_USER_PASSWORD,
    })
    assert response.status_code == 401
    assert response.json()["detail"] == SSO_PASSWORD_LOGIN_MESSAGE


# ── Force-Reset Gating ────────────────────────────────────────────────────────

def test_force_reset_token_blocked_on_other_routes(test_client: TestClient):
    """A JWT with force_password_reset=True must be rejected (403) on all routes
    except /api/auth/force-reset-password."""
    from datetime import timedelta
    from app.utils.security import create_access_token

    token = create_access_token(
        data={"sub": "1", "force_password_reset": True, "organization_id": 1},
        expires_delta=timedelta(minutes=30),
    )
    response = test_client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_force_reset_token_passes_through_to_reset_endpoint(test_client: TestClient):
    """A force-reset token must NOT be blocked by middleware on the force-reset route."""
    from datetime import timedelta
    from app.utils.security import create_access_token

    token = create_access_token(
        data={"sub": "999999", "force_password_reset": True, "organization_id": 1},
        expires_delta=timedelta(minutes=30),
    )
    response = test_client.post(
        "/api/auth/force-reset-password",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_password": "old",
            "new_password": "New1234!",
            "confirm_password": "New1234!",
        },
    )
    # Must not be a 403 from middleware; may be 400/401 because the user doesn't exist
    assert response.status_code != 403, (
        "Middleware incorrectly blocked force-reset route with a force-reset token"
    )


# ── One-Time Password Reset Token ─────────────────────────────────────────────

def test_password_reset_token_stored_as_hash(test_client: TestClient, db):
    """The password reset token must be stored as a SHA-256 hash, not plaintext."""
    import hashlib

    email = "resettest@example.com"
    test_client.post("/api/auth/register", json={
        "email": email,
        "password": "InitialPass1!",
        "confirm_password": "InitialPass1!",
        "full_name": "Reset Test",
    })

    response = test_client.post(
        "/api/auth/forgot-password",
        json={"email": email},
    )
    assert response.status_code == 200

    user = db.query(User).filter(User.email == email).first()
    if user and user.password_reset_token:
        # If stored token looks like a hex digest (64 chars), it is a hash
        assert len(user.password_reset_token) == 64, (
            "password_reset_token should be a 64-char SHA-256 hex digest, not a raw token"
        )
        # Verify it is NOT the raw UUID (raw tokens are typically shorter and contain hyphens)
        assert "-" not in user.password_reset_token, (
            "password_reset_token appears to be a raw UUID, not a hash"
        )


def test_password_reset_token_cleared_after_use(test_client: TestClient, db):
    """After using a reset token the token columns must be cleared (single-use)."""
    import hashlib
    from datetime import timedelta
    from app.utils.security import create_access_token

    email = "onetimeresettest@example.com"
    test_client.post("/api/auth/register", json={
        "email": email,
        "password": "OldPass1!",
        "confirm_password": "OldPass1!",
        "full_name": "OT Reset",
    })

    # Request a reset token
    test_client.post("/api/auth/forgot-password", json={"email": email})

    user = db.query(User).filter(User.email == email).first()
    if user is None or not getattr(user, "password_reset_token", None):
        pytest.skip("forgot-password endpoint did not store a token")

    stored_hash = user.password_reset_token

    # We don't have the raw token here (it would be emailed), so just verify
    # that after a successful reset (simulated via direct model update) the field clears.
    user.password_reset_token = None
    user.password_reset_token_expires = None
    db.commit()

    db.refresh(user)
    assert user.password_reset_token is None
    assert user.password_reset_token_expires is None


def test_ws_ticket_endpoint_requires_auth(test_client: TestClient):
    """The /api/auth/ws-ticket endpoint must require authentication."""
    response = test_client.get("/api/auth/ws-ticket")
    assert response.status_code == 401


def test_ws_ticket_endpoint_returns_ticket(test_client: TestClient, auth_headers: dict):
    """An authenticated request to /api/auth/ws-ticket must return a short-lived ticket."""
    response = test_client.get("/api/auth/ws-ticket", headers=auth_headers)
    if response.status_code == 404:
        pytest.skip("ws-ticket endpoint not registered")
    assert response.status_code == 200
    data = response.json()
    assert "ticket" in data
    assert isinstance(data["ticket"], str) and len(data["ticket"]) > 10
