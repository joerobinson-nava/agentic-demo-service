"""Tests for GET /tasks/latest."""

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


def test_latest_empty_store_returns_404(client):
    resp = client.get("/tasks/latest")
    assert resp.status_code == 404
    assert "detail" in resp.json()


def test_latest_returns_most_recent_of_several(client):
    # Ids are deliberately not monotonic: ordering is by creation, not id.
    payloads = [
        {"id": 5, "title": "First", "status": "todo"},
        {"id": 2, "title": "Second", "status": "in_progress"},
        {"id": 9, "title": "Third", "status": "done"},
    ]
    created = [client.post("/tasks", json=p).json() for p in payloads]

    resp = client.get("/tasks/latest")
    assert resp.status_code == 200
    assert resp.json() == created[-1]


def test_latest_not_shadowed_by_task_id_route(client):
    client.post("/tasks", json={"id": 1, "title": "One"})
    client.post("/tasks", json={"id": 2, "title": "Two"})

    assert client.get("/tasks/latest").status_code == 200
    resp = client.get("/tasks/1")
    assert resp.status_code == 200
    assert resp.json()["title"] == "One"
