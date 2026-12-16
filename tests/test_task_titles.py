"""Tests for GET /tasks/titles."""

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


def test_titles_empty_store(client):
    resp = client.get("/tasks/titles")
    assert resp.status_code == 200
    assert resp.json() == []


def test_titles_several_tasks_in_creation_order(client):
    for task_id, title in [(3, "charlie"), (1, "alpha"), (2, "bravo")]:
        resp = client.post("/tasks", json={"id": task_id, "title": title})
        assert resp.status_code == 201

    resp = client.get("/tasks/titles")
    assert resp.status_code == 200
    titles = resp.json()
    assert titles == ["charlie", "alpha", "bravo"]
    assert all(isinstance(t, str) for t in titles)
