"""FastAPI application for the demo task service.

Demo seams for the agentic platform:
- `GET /tasks` has no `status` filter yet (target for AGENTDEV-1).
- `POST /tasks` does not handle a duplicate id, so it returns 500 today
  (target for AGENTDEV-2).
"""

import os

import httpx
from fastapi import FastAPI, HTTPException

from app.models import Task, TaskCreate
from app.store import store

app = FastAPI(title="Agentic Demo Service", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/tasks", response_model=list[Task])
def list_tasks() -> list[Task]:
    """Return all tasks."""
    return store.list()


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(data: TaskCreate) -> Task:
    """Create a task."""
    return store.add(data)


@app.post("/tasks/notify")
def notify_tasks() -> dict[str, bool]:
    """Post the current task count to the webhook at NOTIFY_URL.

    TLS verification stays on. For a receiver with a self-signed certificate, set
    NOTIFY_CA_BUNDLE to a PEM file containing that certificate (or its CA).
    """
    url = os.environ.get("NOTIFY_URL")
    if not url:
        raise HTTPException(status_code=503, detail="NOTIFY_URL not configured")
    verify = os.environ.get("NOTIFY_CA_BUNDLE") or True
    try:
        resp = httpx.post(url, json={"count": len(store.list())}, verify=verify, timeout=5.0)
        resp.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Notification failed") from None
    return {"sent": True}


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task by id."""
    task = store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
