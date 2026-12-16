"""Tests for GET /tasks/summary."""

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


def test_summary_empty_store(client):
    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {s.value: 0 for s in Status}
    assert all(isinstance(v, int) for v in body.values())


def test_summary_mixed_store(client):
    client.post("/tasks", json={"id": 1, "title": "a", "status": "todo"})
    client.post("/tasks", json={"id": 2, "title": "b", "status": "todo"})
    client.post("/tasks", json={"id": 3, "title": "c", "status": "done"})
    resp = client.get("/tasks/summary")
    assert resp.status_code == 200
    assert resp.json() == {"todo": 2, "in_progress": 0, "done": 1}
