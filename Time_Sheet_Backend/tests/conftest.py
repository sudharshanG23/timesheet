"""
pytest configuration and shared fixtures.
Uses SQLite in-memory database to avoid affecting production data.
"""
import pytest
import asyncio
from typing import AsyncGenerator, Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import httpx

from app.main import app
from app.database import Base, get_db
from app.models import Role, User, Task, Project
from app.utils.rate_limit import limiter

limiter.enabled = False
app.state.limiter.enabled = False

# Test Database

SQLALCHEMY_TEST_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    """Create all tables before tests and drop after."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def db():
    """Fresh DB session for each test."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


def _ensure_auth_user(email: str, password: str, role_name: str, is_admin_value: int, client: TestClient) -> None:
    client.post("/api/auth/register", json={
        "name": role_name.title() + " User",
        "email": email,
        "password": password,
        "confirm_password": password,
        "full_name": role_name.title() + " User",
    })

    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is not None:
            requested = role_name.strip().lower().replace("_", "-")
            if is_admin_value == 1 or requested in {"admin", "org-admin", "system-admin"}:
                canonical_name, canonical_slug, admin_flag = "System Admin", "system-admin", 1
            elif requested in {"manager", "project-manager", "project-admin"}:
                canonical_name, canonical_slug, admin_flag = "Project Manager", "project-manager", 0
            else:
                canonical_name, canonical_slug, admin_flag = "Employee", "employee", 0
            role = (
                db.query(Role)
                .filter(Role.organization_id == user.organization_id, Role.slug == canonical_slug, Role.is_deleted == 0)
                .first()
            )
            if role is None:
                role = Role(organization_id=user.organization_id, name=canonical_name, slug=canonical_slug, is_admin_role=admin_flag, status=1)
                db.add(role)
                db.flush()
            user.role_id = role.id
            user.user_roles = role.id
            user.is_admin = admin_flag
            db.commit()
    finally:
        db.close()


@pytest.fixture(scope="session")
def client():
    """Test client for the FastAPI app."""
    with TestClient(app) as c:
        _ensure_auth_user("test@lightidea.dev", "TestPassword123!", "admin", 1, c)
        yield c


@pytest.fixture(scope="session")
def test_client(client: TestClient):
    """Compatibility alias for tests that still request test_client."""
    return client


@pytest.fixture
def auth_headers(client: TestClient):
    """Login and return auth headers for a reusable test user."""
    _ensure_auth_user("test@lightidea.dev", "TestPassword123!", "admin", 1, client)

    login_resp = client.post("/api/auth/login", data={
        "username": "test@lightidea.dev",
        "password": "TestPassword123!",
    })

    token = ""
    if login_resp.status_code == 200:
        token = login_resp.json().get("access_token", "")

    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def manager_headers(client: TestClient):
    """Login and return auth headers for a manager user."""
    _ensure_auth_user("manager@lightidea.dev", "ManagerPass123!", "manager", 0, client)
    login_resp = client.post("/api/auth/login", data={
        "username": "manager@lightidea.dev",
        "password": "ManagerPass123!",
    })
    token = login_resp.json().get("access_token", "") if login_resp.status_code == 200 else ""
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def current_user_data(client: TestClient, auth_headers: dict):
    """Resolved current user payload for API tests."""
    response = client.get("/api/users/me", headers=auth_headers)
    assert response.status_code == 200
    return response.json()
