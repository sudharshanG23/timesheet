"""Tests for task comment notifications and timestamps."""

from fastapi.testclient import TestClient

from test_tasks import _create_task_for_assignment, _current_user, sample_task_data


def test_add_comment_notifies_and_emails_other_task_participants(
    client: TestClient,
    auth_headers: dict,
    manager_headers: dict,
    sample_task_data: dict,
    monkeypatch,
):
    from app.routers import task_detail as task_detail_router

    reporter = _current_user(client, auth_headers)
    assignee = _current_user(client, manager_headers)
    task = _create_task_for_assignment(
        client,
        auth_headers,
        sample_task_data,
        assigned_to=assignee["id"],
        reporting_to=reporter["id"],
    )

    captured_recipients: list[str] = []

    def fake_send_comment_email(db, *, recipient, task, commenter_name, comment_text):
        captured_recipients.append(recipient.email if recipient else "")
        return True

    monkeypatch.setattr(
        task_detail_router.task_notification_mail_service,
        "send_comment_email",
        fake_send_comment_email,
    )

    response = client.post(
        f"/api/tasks/{task['id']}/comments",
        json={"comment": "Please review the latest update."},
        headers=manager_headers,
    )

    assert response.status_code == 201, response.text
    created_at = response.json()["created_at"]
    assert created_at.endswith("Z") or created_at.endswith("+00:00")
    assert captured_recipients == [reporter["email"]]

    notifications = client.get("/api/notifications", headers=auth_headers)
    assert notifications.status_code == 200, notifications.text
    assert any(
        item["type"] == "comment" and item["entity_id"] == task["id"]
        for item in notifications.json()["items"]
    )


def test_only_comment_author_can_delete_comment(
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
    )

    comment_response = client.post(
        f"/api/tasks/{task['id']}/comments",
        json={"comment": "Author-only delete check"},
        headers=manager_headers,
    )
    assert comment_response.status_code == 201, comment_response.text
    comment_id = comment_response.json()["id"]

    delete_response = client.delete(
        f"/api/tasks/{task['id']}/comments/{comment_id}",
        headers=auth_headers,
    )
    assert delete_response.status_code == 403, delete_response.text

    comments_response = client.get(f"/api/tasks/{task['id']}/comments", headers=auth_headers)
    assert comments_response.status_code == 200, comments_response.text
    assert any(comment["id"] == comment_id for comment in comments_response.json())
