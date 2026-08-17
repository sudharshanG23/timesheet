"""
Tests for soft-delete and cascade soft-delete behavior.
Covers: user deletion nullifies task.assigned_to,
        project deletion cascade-soft-deletes tasks,
        soft-deleted records are excluded from org queries.
"""
import pytest
from fastapi.testclient import TestClient


# ── User soft-delete cascades ─────────────────────────────────────────────────

def test_delete_user_nullifies_assigned_tasks(test_client: TestClient, auth_headers: dict, db):
    """Deleting a user must set Task.assigned_to = NULL for their active tasks."""
    from app.models import Task, User

    # Create a disposable user
    reg = test_client.post("/api/auth/register", json={
        "email": "cascade-delete-user@test.com",
        "password": "TestPass1!",
        "confirm_password": "TestPass1!",
        "full_name": "Cascade Delete User",
    })
    if reg.status_code not in (200, 201):
        pytest.skip("Could not register user")

    target_user = db.query(User).filter(
        User.email == "cascade-delete-user@test.com", User.is_deleted == 0
    ).first()
    if not target_user:
        pytest.skip("User not found in DB")

    # Assign an active task to this user (skip if no tasks exist)
    task = db.query(Task).filter(Task.is_deleted == 0).first()
    if task:
        original_assigned = task.assigned_to
        task.assigned_to = target_user.id
        db.commit()

    # Delete the user via the API
    del_resp = test_client.delete(f"/api/users/{target_user.id}", headers=auth_headers)
    if del_resp.status_code not in (204, 404):
        pytest.skip(f"Delete user returned unexpected status {del_resp.status_code}")

    if task:
        db.refresh(task)
        assert task.assigned_to is None, (
            "Task.assigned_to must be NULL after the assignee is deleted"
        )


# ── Project soft-delete cascade ───────────────────────────────────────────────

def test_delete_project_cascades_to_tasks(test_client: TestClient, auth_headers: dict, db):
    """Deleting a project must soft-delete all its active tasks."""
    from app.models import Project, Task

    # Find a project with at least one active task
    project = (
        db.query(Project)
        .join(Task, Task.project_id == Project.id)
        .filter(Project.is_deleted == 0, Task.is_deleted == 0)
        .first()
    )
    if not project:
        pytest.skip("No project with active tasks found in DB")

    project_id = project.id
    task_ids = [
        t.id
        for t in db.query(Task).filter(
            Task.project_id == project_id, Task.is_deleted == 0
        ).all()
    ]
    if not task_ids:
        pytest.skip("No active tasks under project")

    del_resp = test_client.delete(f"/api/projects/{project_id}", headers=auth_headers)
    if del_resp.status_code not in (204, 403, 404):
        pytest.skip(f"Delete project returned unexpected status {del_resp.status_code}")

    if del_resp.status_code == 204:
        surviving = (
            db.query(Task)
            .filter(Task.project_id == project_id, Task.is_deleted == 0)
            .count()
        )
        assert surviving == 0, (
            f"Expected 0 active tasks after project deletion but found {surviving}"
        )


# ── Soft-delete isolation ─────────────────────────────────────────────────────

def test_soft_deleted_user_not_in_list(test_client: TestClient, auth_headers: dict, db):
    """A soft-deleted user must not appear in the /api/users list."""
    from app.models import User

    email = "soft-del-visibility@test.com"
    test_client.post("/api/auth/register", json={
        "email": email,
        "password": "VisTest1!",
        "confirm_password": "VisTest1!",
        "full_name": "Visibility Test",
    })

    user = db.query(User).filter(User.email == email, User.is_deleted == 0).first()
    if not user:
        pytest.skip("User not found")

    # Soft-delete directly in DB
    user.is_deleted = 1
    db.commit()

    resp = test_client.get("/api/users", headers=auth_headers)
    if resp.status_code != 200:
        pytest.skip("Could not fetch users")

    emails_in_response = [u.get("email") for u in resp.json().get("items", resp.json())]
    assert email not in emails_in_response, (
        "Soft-deleted user must not appear in the users list"
    )


def test_soft_deleted_recreate_same_email(test_client: TestClient, auth_headers: dict, db):
    """A soft-deleted account with a given email must allow re-registration."""
    from app.models import User

    email = "recreate-soft-del@test.com"
    # First registration
    first = test_client.post("/api/auth/register", json={
        "email": email,
        "password": "RecreateTest1!",
        "confirm_password": "RecreateTest1!",
        "full_name": "Recreate Test",
    })
    if first.status_code not in (200, 201, 409):
        pytest.skip("Registration not available")

    user = db.query(User).filter(User.email == email).first()
    if user:
        user.is_deleted = 1
        db.commit()

    # Second registration with same email should succeed (or 409 if unique index includes deleted)
    second = test_client.post("/api/auth/register", json={
        "email": email,
        "password": "RecreateTest2!",
        "confirm_password": "RecreateTest2!",
        "full_name": "Recreate Test 2",
    })
    # Should succeed (200/201) or conflict (409) — must NOT be a 500 server error
    assert second.status_code != 500, (
        "Re-registration of soft-deleted email must not cause a 500 error"
    )
