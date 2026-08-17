"""Notification rule compatibility tests."""

from fastapi.testclient import TestClient


def test_notification_rules_are_reported_as_unsupported_without_schema_errors(client: TestClient, auth_headers: dict):
    list_response = client.get("/api/notifications/rules", headers=auth_headers)
    assert list_response.status_code == 200, list_response.text
    assert list_response.json() == []

    create_response = client.post(
        "/api/notifications/rules",
        headers=auth_headers,
        json={
            "rule_type": "reminder",
            "name": "Due soon",
            "trigger_event": "due_soon",
            "trigger_offset_hours": 24,
            "action_type": "notify_assignee",
            "is_active": True,
        },
    )
    assert create_response.status_code == 501
    assert "not supported" in create_response.json()["detail"].lower()
