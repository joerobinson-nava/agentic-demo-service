"""Tests for GET /tasks/done-count."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client():
    return TestClient(app)


def test_done_count_empty_store(client):
    resp = client.get("/tasks/done-count")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"count": 0}
    assert isinstance(body["count"], int)


def test_done_count_with_done_tasks(client):
    client.post("/tasks", json={"id": 1, "title": "a", "status": "done"})
    client.post("/tasks", json={"id": 2, "title": "b", "status": "done"})
    client.post("/tasks", json={"id": 3, "title": "c", "status": "todo"})
    client.post("/tasks", json={"id": 4, "title": "d", "status": "in_progress"})

    resp = client.get("/tasks/done-count")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"count": 2}
    assert isinstance(body["count"], int)
