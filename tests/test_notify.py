"""Tests for POST /tasks/notify; the HTTP call is faked, no network is used."""

from unittest.mock import MagicMock

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

URL = "https://hooks.internal/x"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.delenv("NOTIFY_CA_BUNDLE", raising=False)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def calls(monkeypatch):
    recorded = []

    def fake_post(url, **kwargs):
        recorded.append((url, kwargs))
        return MagicMock()

    monkeypatch.setattr("app.main.httpx.post", fake_post)
    return recorded


def _create(client, n):
    for i in range(n):
        client.post("/tasks", json={"id": i + 1, "title": f"t{i}"})


def test_notify_sends_count(client, calls):
    _create(client, 2)
    resp = client.post("/tasks/notify")
    assert resp.status_code == 200
    assert resp.json() == {"sent": True}
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == URL
    assert kwargs["json"] == {"count": 2}
    assert kwargs["verify"] is not False


def test_notify_uses_ca_bundle(client, calls, monkeypatch):
    monkeypatch.setenv("NOTIFY_CA_BUNDLE", "/path/ca.pem")
    assert client.post("/tasks/notify").status_code == 200
    assert calls[0][1]["verify"] == "/path/ca.pem"


def test_notify_missing_url(client, calls, monkeypatch):
    monkeypatch.delenv("NOTIFY_URL")
    assert client.post("/tasks/notify").status_code == 503
    assert calls == []


def test_notify_upstream_error(client, monkeypatch):
    def boom(url, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr("app.main.httpx.post", boom)
    resp = client.post("/tasks/notify")
    assert resp.status_code == 502
    assert URL not in resp.text
