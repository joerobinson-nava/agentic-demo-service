"""Tests for GET /tasks/titles-desc."""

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


def test_titles_desc_empty_store(client):
    resp = client.get("/tasks/titles-desc")
    assert resp.status_code == 200
    assert resp.json() == []


def test_titles_desc_several_tasks_newest_first(client):
    # Ids are deliberately not monotonic: order must follow creation, not id.
    for task_id, title in [(5, "first"), (2, "second"), (9, "third")]:
        resp = client.post("/tasks", json={"id": task_id, "title": title})
        assert resp.status_code == 201

    resp = client.get("/tasks/titles-desc")
    assert resp.status_code == 200
    body = resp.json()
    assert body == ["third", "second", "first"]
    assert all(isinstance(title, str) for title in body)
