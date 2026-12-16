"""Tests for POST /tasks/export."""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_export_dir
from app.store import store


@pytest.fixture(autouse=True)
def _clear_store():
    store.clear()
    yield
    store.clear()


@pytest.fixture
def export_dir(tmp_path):
    root = tmp_path / "exports"
    root.mkdir()
    app.dependency_overrides[get_export_dir] = lambda: root.resolve()
    yield root
    app.dependency_overrides.pop(get_export_dir, None)


@pytest.fixture
def client(export_dir):
    return TestClient(app)


def test_export_empty_store(client, export_dir):
    resp = client.post("/tasks/export", json={"path": "tasks.json"})
    assert resp.status_code == 200
    assert resp.json() == {"path": "tasks.json", "count": 0}
    assert json.loads((export_dir / "tasks.json").read_text()) == []


def test_export_two_tasks(client, export_dir):
    client.post("/tasks", json={"id": 1, "title": "One"})
    client.post("/tasks", json={"id": 2, "title": "Two", "status": "done"})

    resp = client.post("/tasks/export", json={"path": "tasks.json"})
    assert resp.status_code == 200
    assert resp.json() == {"path": "tasks.json", "count": 2}
    exported = json.loads((export_dir / "tasks.json").read_text())
    assert len(exported) == 2
    assert exported == client.get("/tasks").json()


def test_export_overwrites_existing_file(client, export_dir):
    client.post("/tasks/export", json={"path": "tasks.json"})
    client.post("/tasks", json={"id": 1, "title": "One"})
    resp = client.post("/tasks/export", json={"path": "tasks.json"})
    assert resp.json()["count"] == 1
    assert len(json.loads((export_dir / "tasks.json").read_text())) == 1
    assert [p.name for p in export_dir.iterdir()] == ["tasks.json"]


@pytest.mark.parametrize("path", ["../evil.json", "a/../../evil.json", "/etc/passwd", "a\x00b"])
def test_export_rejects_escaping_paths(client, export_dir, path):
    resp = client.post("/tasks/export", json={"path": path})
    assert resp.status_code == 400
    assert not (export_dir.parent / "evil.json").exists()


def test_export_rejects_absolute_path_outside_dir(client, export_dir):
    outside = export_dir.parent / "evil.json"
    resp = client.post("/tasks/export", json={"path": str(outside)})
    assert resp.status_code == 400
    assert not outside.exists()


def test_export_rejects_symlink_escape(client, export_dir, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    try:
        (export_dir / "link").symlink_to(other, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks not supported")
    resp = client.post("/tasks/export", json={"path": "link/x.json"})
    assert resp.status_code == 400
    assert not (other / "x.json").exists()


def test_export_rejects_empty_path(client):
    assert client.post("/tasks/export", json={"path": ""}).status_code == 422


def test_export_rejects_directory_and_missing_parent(client, export_dir):
    (export_dir / "sub").mkdir()
    assert client.post("/tasks/export", json={"path": "sub"}).status_code == 400
    assert client.post("/tasks/export", json={"path": "nope/x.json"}).status_code == 400
