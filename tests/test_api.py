"""API tests covering current (baseline) behavior.

These tests are all green on the baseline. They intentionally do not cover the
`status` filter (AGENTDEV-1) or the duplicate-id case (AGENTDEV-2); those are
added by the agentic platform as part of the demo.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import TASK_STATUSES
from app.store import store


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_list_tasks_empty(client):
    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert resp.json() == []


def test_create_and_list_task(client):
    payload = {"id": 1, "title": "Write demo", "status": "todo"}
    resp = client.post("/tasks", json=payload)
    assert resp.status_code == 201
    assert resp.json() == payload

    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert resp.json() == [payload]


def test_create_task_defaults_status_to_todo(client):
    resp = client.post("/tasks", json={"id": 2, "title": "No status"})
    assert resp.status_code == 201
    assert resp.json()["status"] == "todo"


def test_get_task(client):
    client.post("/tasks", json={"id": 3, "title": "Fetch me", "status": "done"})
    resp = client.get("/tasks/3")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Fetch me"


def test_get_missing_task_returns_404(client):
    resp = client.get("/tasks/999")
    assert resp.status_code == 404


def test_summary_empty_store(client):
    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    assert resp.json() == {s: 0 for s in TASK_STATUSES} | {"total": 0}


def test_summary_counts_multiple_statuses(client):
    for task_id, status in [(1, "todo"), (2, "todo"), (3, "done")]:
        resp = client.post(
            "/tasks", json={"id": task_id, "title": f"t{task_id}", "status": status}
        )
        assert resp.status_code == 201

    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == set(TASK_STATUSES) | {"total"}
    assert body["todo"] == 2
    assert body["done"] == 1
    assert body["in_progress"] == 0
    assert body["total"] == 3


def test_summary_route_resolves_before_task_id(client):
    client.post("/tasks", json={"id": 7, "title": "Seven", "status": "done"})

    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert "id" not in resp.json()

    assert client.get("/tasks/7").json()["title"] == "Seven"
    assert client.get("/tasks/999").status_code == 404
