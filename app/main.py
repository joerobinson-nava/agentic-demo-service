"""FastAPI application for the demo task service.

Demo seams for the agentic platform:
- `GET /tasks` has no `status` filter yet (target for AGENTDEV-1).
- `POST /tasks` does not handle a duplicate id, so it returns 500 today
  (target for AGENTDEV-2).
"""

import json
import os
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException

from app.models import Task, TaskCreate, TaskExportRequest, TaskExportResult
from app.store import store

app = FastAPI(title="Agentic Demo Service", version="0.1.0")


def get_export_dir() -> Path:
    """Return the directory exports are confined to (env `TASK_EXPORT_DIR`)."""
    export_dir = Path(os.environ.get("TASK_EXPORT_DIR", "./exports")).resolve()
    export_dir.mkdir(parents=True, exist_ok=True)
    return export_dir


def _resolve_export_path(export_dir: Path, raw: str) -> Path:
    """Resolve `raw` inside `export_dir`, raising HTTP 400 if it escapes or is unusable."""
    invalid = HTTPException(status_code=400, detail="Invalid export path")
    requested = Path(raw)
    if "\x00" in raw or requested.is_absolute() or ".." in requested.parts:
        raise invalid
    candidate = (export_dir / requested).resolve()
    if (
        not candidate.is_relative_to(export_dir)
        or candidate.is_dir()
        or not candidate.parent.is_dir()
    ):
        raise invalid
    return candidate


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


@app.post("/tasks/export", response_model=TaskExportResult)
def export_tasks(
    data: TaskExportRequest, export_dir: Path = Depends(get_export_dir)
) -> TaskExportResult:
    """Write all tasks as a JSON list to a file inside the export directory."""
    target = _resolve_export_path(export_dir, data.path)
    tasks = [task.model_dump(mode="json") for task in store.list()]
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=target.parent, suffix=".tmp", delete=False
        ) as tmp:
            tmp_name = tmp.name
            json.dump(tasks, tmp)
        os.replace(tmp_name, target)
    except OSError:
        if tmp_name is not None:
            Path(tmp_name).unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Export failed") from None
    return TaskExportResult(path=data.path, count=len(tasks))


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task by id."""
    task = store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
