"""Tests for token revocation (logout) and new auth endpoints.

Covers:
- ``POST /api/auth/logout`` — denylists the bearer token's ``jti`` so subsequent
  requests with the same token are rejected (401).
- ``GET /healthz`` and ``GET /readyz`` — liveness/readiness probes.
- ``POST /api/auth/set-password`` — guard rails for non-SSO callers.
- Login enumeration leak: SSO users with bad password get the generic message,
  not the legacy SSO-specific 401.
"""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthz_always_ok(client: TestClient):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_returns_ready(client: TestClient):
    response = client.get("/readyz")
    # Test DB is up via the conftest fixture so readiness should pass.
    assert response.status_code == 200
    body = response.json()
    assert body.get("status") == "ready"
    assert body.get("database") == "connected"


def test_logout_revokes_token(client: TestClient, auth_headers: dict):
    """After logout, the same token should be rejected as unauthorized."""
    # Sanity check: the token works before logout.
    me_before = client.get("/api/users/me", headers=auth_headers)
    assert me_before.status_code == 200

    logout_resp = client.post("/api/auth/logout", headers=auth_headers)
    assert logout_resp.status_code == 204

    me_after = client.get("/api/users/me", headers=auth_headers)
    assert me_after.status_code == 401

    # Idempotent — second logout with the same (now revoked) token should
    # also fail authentication (because get_current_active_user runs first).
    logout_again = client.post("/api/auth/logout", headers=auth_headers)
    assert logout_again.status_code == 401


def test_access_token_cookie_authenticates_browser_request(client: TestClient):
    """Browser requests can authenticate with the HttpOnly session cookie."""

    email = "cookie-auth@lightidea.dev"
    password = "CookiePassword123!"
    client.post(
        "/api/auth/register",
        json={
            "name": "Cookie Auth User",
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "Cookie Auth User",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.get("/api/users/me", cookies={"access_token": token})
    assert response.status_code == 200
    assert response.json()["email"] == email


def test_authorization_header_takes_precedence_over_cookie(client: TestClient):
    """A supplied bearer token is authoritative even if a cookie is present."""

    email = "cookie-priority@lightidea.dev"
    password = "CookiePassword123!"
    client.post(
        "/api/auth/register",
        json={
            "name": "Cookie Priority User",
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "Cookie Priority User",
        },
    )

    login = client.post(
        "/api/auth/login",
        data={"username": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    response = client.get(
        "/api/users/me",
        headers={"Authorization": "Bearer invalid-token"},
        cookies={"access_token": token},
    )
    assert response.status_code == 401


def test_set_password_rejects_non_sso(client: TestClient):
    """The set-password endpoint must refuse non-SSO callers.

    A fresh session is needed because the shared ``auth_headers`` token may
    have been revoked by ``test_logout_revokes_token``.
    """
    login = client.post(
        "/api/auth/login",
        data={"username": "test@lightidea.dev", "password": "TestPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/auth/set-password",
        headers=headers,
        json={
            "new_password": "NewPassword456!",
            "confirm_password": "NewPassword456!",
        },
    )
    assert resp.status_code == 400
    assert "SSO" in resp.json().get("detail", "")


def test_bad_password_returns_generic_error(client: TestClient):
    """Wrong password must return the generic 'Incorrect email or password'.

    Even if the email belongs to a known account (and even an SSO one), the
    error string must not reveal account-shape information.
    """
    resp = client.post(
        "/api/auth/login",
        data={"username": "test@lightidea.dev", "password": "definitely-wrong-pw"},
    )
    assert resp.status_code == 401
    detail = resp.json().get("detail", "")
    assert detail == "Incorrect email or password"
