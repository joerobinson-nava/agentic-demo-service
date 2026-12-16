"""Tests for POST /tasks/notify."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

URL = "https://hooks.internal.example/notify"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def calls(monkeypatch):
    recorded = []

    def fake_post(url, **kwargs):
        recorded.append((url, kwargs))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr("app.main.httpx.post", fake_post)
    return recorded


def _add_tasks(client, n):
    for i in range(n):
        client.post("/tasks", json={"id": i, "title": f"t{i}"})


def test_notify_sends_count_with_ca_bundle(client, calls, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setenv("NOTIFY_CA_BUNDLE", "/tmp/ca.pem")
    _add_tasks(client, 2)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert resp.json() == {"sent": True}
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == URL
    assert kwargs["json"] == {"count": 2}
    assert kwargs["verify"] == "/tmp/ca.pem"
    assert kwargs["verify"] is not False


def test_notify_verifies_with_system_trust_store_by_default(client, calls, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.delenv("NOTIFY_CA_BUNDLE", raising=False)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert calls[0][1]["json"] == {"count": 0}
    assert calls[0][1]["verify"] is True


def test_notify_without_url_returns_503(client, calls, monkeypatch):
    monkeypatch.delenv("NOTIFY_URL", raising=False)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 503
    assert calls == []


def test_notify_connection_error_returns_502(client, monkeypatch):
    def failing_post(url, **kwargs):
        raise httpx.ConnectError("boom")

    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setattr("app.main.httpx.post", failing_post)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
    assert URL not in resp.text


def test_notify_upstream_500_returns_502(client, monkeypatch):
    def error_post(url, **kwargs):
        return httpx.Response(500, request=httpx.Request("POST", url))

    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setattr("app.main.httpx.post", error_post)

    assert client.post("/tasks/notify").status_code == 502
