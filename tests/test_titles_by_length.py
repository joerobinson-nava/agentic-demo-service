"""Tests for GET /tasks/titles-by-length."""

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


def _create(client, titles):
    for task_id, title in enumerate(titles, start=1):
        assert client.post("/tasks", json={"id": task_id, "title": title}).status_code == 201


def test_titles_by_length_empty_store(client):
    resp = client.get("/tasks/titles-by-length")
    assert resp.status_code == 200
    assert resp.json() == []


def test_titles_by_length_sorted_with_stable_ties(client):
    _create(client, ["ccc", "a", "bb", "zz", "dddd", "y"])
    resp = client.get("/tasks/titles-by-length")
    assert resp.status_code == 200
    assert resp.json() == ["a", "y", "bb", "zz", "ccc", "dddd"]


def test_titles_by_length_ties_follow_creation_order_not_alphabet(client):
    _create(client, ["zz", "bb", "y", "a"])
    resp = client.get("/tasks/titles-by-length")
    assert resp.status_code == 200
    assert resp.json() == ["y", "a", "zz", "bb"]
