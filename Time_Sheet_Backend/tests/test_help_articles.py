"""Focused tests for help article slug routing and soft-delete slug reuse safety."""

from fastapi.testclient import TestClient


def test_help_article_slug_route_resolves_before_id_route(client: TestClient, auth_headers: dict):
    category = client.post(
        "/api/help-categories",
        headers=auth_headers,
        json={"title": "Getting Started Slug Route", "sort_order": 1, "is_active": 1},
    )
    assert category.status_code == 201, category.text

    article = client.post(
        "/api/help-articles",
        headers=auth_headers,
        json={
            "title": "Open Timesheet",
            "category_id": category.json()["id"],
            "content": "How to open a timesheet.",
            "is_published": 1,
        },
    )
    assert article.status_code == 201, article.text

    slug_response = client.get(f"/api/help-articles/slug/{article.json()['slug']}", headers=auth_headers)
    assert slug_response.status_code == 200, slug_response.text
    assert slug_response.json()["id"] == article.json()["id"]


def test_deleted_help_article_slug_does_not_cause_unique_conflict(client: TestClient, auth_headers: dict):
    category = client.post(
        "/api/help-categories",
        headers=auth_headers,
        json={"title": "Slug Conflict Safety", "sort_order": 1, "is_active": 1},
    )
    assert category.status_code == 201, category.text

    payload = {
        "title": "Reusable Help Article",
        "category_id": category.json()["id"],
        "content": "First version.",
        "is_published": 1,
    }
    first = client.post("/api/help-articles", headers=auth_headers, json=payload)
    assert first.status_code == 201, first.text

    delete_response = client.delete(f"/api/help-articles/{first.json()['id']}", headers=auth_headers)
    assert delete_response.status_code == 204, delete_response.text

    second = client.post("/api/help-articles", headers=auth_headers, json={**payload, "content": "Second version."})
    assert second.status_code == 201, second.text
    assert second.json()["slug"] != first.json()["slug"]
