"""FastAPI application for the demo task service.

Demo seams for the agentic platform:
- `GET /tasks` has no `status` filter yet (target for AGENTDEV-1).
- `POST /tasks` does not handle a duplicate id, so it returns 500 today
  (target for AGENTDEV-2).
"""

import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException

from app.models import Task, TaskCreate
from app.store import store

app = FastAPI(title="Agentic Demo Service", version="0.1.0")


def require_admin_key(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> None:
    """Reject the request unless X-Admin-Key matches the ADMIN_API_KEY env var.

    The key is read per request and there is no default, so the endpoint
    fails closed when the variable is unset or empty.
    """
    expected = os.environ.get("ADMIN_API_KEY")
    if not expected or x_admin_key is None:
        raise HTTPException(status_code=401, detail="Unauthorized")
    if not secrets.compare_digest(x_admin_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Unauthorized")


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


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task by id."""
    task = store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.get("/admin/stats", dependencies=[Depends(require_admin_key)])
def admin_stats() -> dict[str, int]:
    """Return task statistics. Requires a valid X-Admin-Key header."""
    return {"tasks": len(store.list())}
