"""Tests for POST /tasks/notify."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

WEBHOOK = "https://hooks.internal/notify"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def fake_post(monkeypatch):
    calls = []
    state = {"status": 200, "error": None}

    def _post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        if state["error"]:
            raise state["error"]
        return httpx.Response(state["status"], request=httpx.Request("POST", url))

    monkeypatch.setattr("app.main.httpx.post", _post)
    _post.calls = calls
    _post.state = state
    return _post


def _create_tasks(client, n):
    for i in range(n):
        assert client.post("/tasks", json={"id": i, "title": f"t{i}"}).status_code == 201


def test_notify_sends_count_with_verification_on(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", WEBHOOK)
    monkeypatch.delenv("NOTIFY_CA_BUNDLE", raising=False)
    _create_tasks(client, 2)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert resp.json() == {"sent": True}
    assert len(fake_post.calls) == 1
    call = fake_post.calls[0]
    assert call["url"] == WEBHOOK
    assert call["json"] == {"count": 2}
    assert call["verify"] is True


def test_notify_uses_ca_bundle(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", WEBHOOK)
    monkeypatch.setenv("NOTIFY_CA_BUNDLE", "/tmp/ca.pem")

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert fake_post.calls[0]["verify"] == "/tmp/ca.pem"
    assert fake_post.calls[0]["json"] == {"count": 0}


def test_notify_without_url_returns_503(client, fake_post, monkeypatch):
    monkeypatch.delenv("NOTIFY_URL", raising=False)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 503
    assert fake_post.calls == []


def test_notify_connection_error_returns_502(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", WEBHOOK)
    fake_post.state["error"] = httpx.ConnectError("boom")

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
    assert WEBHOOK not in resp.text


def test_notify_webhook_error_status_returns_502(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", WEBHOOK)
    fake_post.state["status"] = 500

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
