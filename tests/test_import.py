"""Tests for POST /tasks/import. The HTTP fetch is mocked; no network is used."""

import pytest
from fastapi.testclient import TestClient

from app import importer
from app.main import app
from app.store import store

URL = "https://tasks.example.com/tasks.json"


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def allowlist(monkeypatch):
    monkeypatch.setenv("TASK_IMPORT_ALLOWED_HOSTS", "tasks.example.com")


@pytest.fixture
def fetch(monkeypatch):
    """Replace the fetch seam with a spy returning `fetch.result`."""
    calls = []

    def fake(url):
        calls.append(url)
        if isinstance(fetch.result, Exception):
            raise fetch.result
        return fetch.result

    fetch.calls = calls
    fetch.result = []
    monkeypatch.setattr(importer, "fetch_tasks_json", fake)
    return fetch


def test_import_empty_list(client, allowlist, fetch):
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 200
    assert resp.json() == {"imported": 0}
    assert client.get("/tasks").json() == []
    assert fetch.calls == [URL]


def test_import_two_tasks(client, allowlist, fetch):
    fetch.result = [
        {"id": 1, "title": "First"},
        {"id": 2, "title": "Second", "status": "done"},
    ]
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 200
    assert resp.json() == {"imported": 2}
    tasks = client.get("/tasks").json()
    assert [t["title"] for t in tasks] == ["First", "Second"]
    assert tasks[1]["status"] == "done"


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example.org/tasks.json",
        "http://tasks.example.com/tasks.json",
        "https://169.254.169.254/",
        "https://[::1]/tasks.json",
        "https://user:pw@tasks.example.com/tasks.json",
        "https:///tasks.json",
        "not a url",
    ],
)
def test_import_rejects_disallowed_urls(client, allowlist, fetch, url):
    resp = client.post("/tasks/import", json={"url": url})
    assert resp.status_code == 400
    assert fetch.calls == []


def test_import_denied_when_allowlist_unset(client, monkeypatch, fetch):
    monkeypatch.delenv("TASK_IMPORT_ALLOWED_HOSTS", raising=False)
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 400
    assert fetch.calls == []


def test_import_allowlist_is_case_insensitive(client, monkeypatch, fetch):
    monkeypatch.setenv("TASK_IMPORT_ALLOWED_HOSTS", " Tasks.Example.COM ")
    resp = client.post("/tasks/import", json={"url": "https://TASKS.example.com/x"})
    assert resp.status_code == 200


def test_import_invalid_item_is_atomic(client, allowlist, fetch):
    fetch.result = [{"id": 1, "title": "Good"}, {"id": 2}]
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 422
    assert client.get("/tasks").json() == []


def test_import_duplicate_id_is_atomic(client, allowlist, fetch):
    client.post("/tasks", json={"id": 2, "title": "Existing"})
    fetch.result = [{"id": 1, "title": "New"}, {"id": 2, "title": "Clash"}]
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 422
    assert [t["id"] for t in client.get("/tasks").json()] == [2]


def test_import_duplicate_ids_within_payload(client, allowlist, fetch):
    fetch.result = [{"id": 1, "title": "A"}, {"id": 1, "title": "B"}]
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 422
    assert client.get("/tasks").json() == []


def test_import_too_many_tasks(client, allowlist, fetch, monkeypatch):
    monkeypatch.setattr(importer, "MAX_TASKS", 1)
    fetch.result = [{"id": 1, "title": "A"}, {"id": 2, "title": "B"}]
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 422
    assert client.get("/tasks").json() == []


def test_import_payload_error_returns_422(client, allowlist, fetch):
    fetch.result = importer.ImportPayloadError("not a list")
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 422


def test_import_fetch_error_returns_502(client, allowlist, fetch):
    fetch.result = importer.ImportFetchError("boom")
    resp = client.post("/tasks/import", json={"url": URL})
    assert resp.status_code == 502
    assert resp.json() == {"detail": "Failed to fetch tasks"}


def test_import_requires_url(client, allowlist, fetch):
    assert client.post("/tasks/import", json={}).status_code == 422
