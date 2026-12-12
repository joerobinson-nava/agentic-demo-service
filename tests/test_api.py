"""API tests covering current (baseline) behavior.

These tests are all green on the baseline. They intentionally do not cover the
`status` filter (AGENTDEV-1) or the duplicate-id case (AGENTDEV-2); those are
added by the agentic platform as part of the demo.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Status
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


def _empty_summary():
    return {**{status.value: 0 for status in Status}, "total": 0}


def test_task_summary_empty_store(client):
    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    assert resp.json() == _empty_summary()


def test_task_summary_counts_by_status(client):
    for task_id, status in [(1, "todo"), (2, "todo"), (3, "done")]:
        resp = client.post(
            "/tasks", json={"id": task_id, "title": f"t{task_id}", "status": status}
        )
        assert resp.status_code == 201

    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    assert resp.json() == {**_empty_summary(), "todo": 2, "done": 1, "total": 3}


def test_task_summary_route_not_parsed_as_task_id(client):
    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert "id" not in body
    assert set(body) == {status.value for status in Status} | {"total"}
