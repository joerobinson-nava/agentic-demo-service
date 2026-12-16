"""Tests for POST /tasks/notify."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

URL = "https://hook.internal/notify"
CA_BUNDLE = "/etc/ssl/hook-ca.pem"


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
    monkeypatch.delenv("NOTIFY_URL", raising=False)
    monkeypatch.delenv("NOTIFY_CA_BUNDLE", raising=False)
    return recorded


def _create_tasks(client, n):
    for i in range(1, n + 1):
        assert client.post("/tasks", json={"id": i, "title": f"t{i}"}).status_code == 201


def test_notify_sends_count(client, calls, monkeypatch):
    _create_tasks(client, 2)
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setenv("NOTIFY_CA_BUNDLE", CA_BUNDLE)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert resp.json() == {"sent": True}
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == URL
    assert kwargs["json"] == {"count": 2}
    assert kwargs["verify"] == CA_BUNDLE
    assert kwargs["verify"] is not False


def test_notify_default_verification(client, calls, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert calls[0][1]["verify"] is True
    assert calls[0][1]["json"] == {"count": 0}


def test_notify_missing_url(client, calls):
    resp = client.post("/tasks/notify")

    assert resp.status_code == 500
    assert calls == []


def test_notify_upstream_failure(client, monkeypatch):
    def failing_post(url, **kwargs):
        raise httpx.ConnectError("boom")

    monkeypatch.setattr("app.main.httpx.post", failing_post)
    monkeypatch.setenv("NOTIFY_URL", URL)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
    assert URL not in resp.text
