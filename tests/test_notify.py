"""Tests for POST /tasks/notify."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.store import store

URL = "https://hooks.internal/notify"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("NOTIFY_URL", raising=False)
    monkeypatch.delenv("NOTIFY_CA_BUNDLE", raising=False)


@pytest.fixture
def client():
    return TestClient(main.app)


class FakePost:
    def __init__(self, error: Exception | None = None):
        self.calls: list[tuple[tuple, dict]] = []
        self.error = error

    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error:
            raise self.error
        return httpx.Response(200, request=httpx.Request("POST", URL))


@pytest.fixture
def fake_post(monkeypatch):
    fake = FakePost()
    monkeypatch.setattr(main.httpx, "post", fake)
    return fake


def _create_tasks(client, n):
    for i in range(n):
        client.post("/tasks", json={"id": i, "title": f"t{i}"})


def test_notify_sends_count_with_verification_on(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    _create_tasks(client, 2)

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert resp.json() == {"sent": True}
    ((args, kwargs),) = fake_post.calls
    assert args == (URL,)
    assert kwargs["json"] == {"count": 2}
    assert kwargs["verify"] is True


def test_notify_uses_ca_bundle(client, fake_post, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setenv("NOTIFY_CA_BUNDLE", "/path/ca.pem")

    resp = client.post("/tasks/notify")

    assert resp.status_code == 200
    assert fake_post.calls[0][1]["verify"] == "/path/ca.pem"


def test_notify_missing_url(client, fake_post):
    resp = client.post("/tasks/notify")

    assert resp.status_code == 500
    assert fake_post.calls == []


def test_notify_upstream_connect_error(client, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setattr(main.httpx, "post", FakePost(httpx.ConnectError("boom")))

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
    assert resp.json() == {"detail": "Notification failed"}


def test_notify_upstream_error_status(client, monkeypatch):
    monkeypatch.setenv("NOTIFY_URL", URL)
    monkeypatch.setattr(
        main.httpx,
        "post",
        lambda *a, **k: httpx.Response(500, request=httpx.Request("POST", URL)),
    )

    resp = client.post("/tasks/notify")

    assert resp.status_code == 502
