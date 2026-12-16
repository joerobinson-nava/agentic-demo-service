"""Tests for the key-protected GET /admin/stats endpoint."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

TEST_KEY = "test-admin-key"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", TEST_KEY)
    return TestClient(app)


def test_stats_with_correct_key(client):
    client.post("/tasks", json={"id": 1, "title": "One"})
    client.post("/tasks", json={"id": 2, "title": "Two"})
    resp = client.get("/admin/stats", headers={"X-Admin-Key": TEST_KEY})
    assert resp.status_code == 200
    assert resp.json() == {"tasks": 2}


def test_stats_with_wrong_key(client):
    resp = client.get("/admin/stats", headers={"X-Admin-Key": "wrong"})
    assert resp.status_code == 401


def test_stats_with_missing_header(client):
    resp = client.get("/admin/stats")
    assert resp.status_code == 401


def test_stats_fails_closed_when_key_unset(client, monkeypatch):
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    resp = client.get("/admin/stats", headers={"X-Admin-Key": TEST_KEY})
    assert resp.status_code == 401


def test_stats_fails_closed_when_key_empty(client, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "")
    resp = client.get("/admin/stats", headers={"X-Admin-Key": ""})
    assert resp.status_code == 401
