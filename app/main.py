"""FastAPI application for the demo task service.

Demo seams for the agentic platform:
- `GET /tasks` has no `status` filter yet (target for AGENTDEV-1).
- `POST /tasks` does not handle a duplicate id, so it returns 500 today
  (target for AGENTDEV-2).
"""

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from app import importer
from app.models import Task, TaskCreate, TaskImportRequest, TaskImportResult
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


@app.post("/tasks/import", response_model=TaskImportResult)
def import_tasks(request: TaskImportRequest) -> TaskImportResult:
    """Import tasks from a JSON list served at an allowlisted https URL."""
    try:
        url = importer.validate_import_url(request.url)
    except importer.ImportURLError:
        raise HTTPException(status_code=400, detail="Import URL is not allowed") from None
    try:
        raw_items = importer.fetch_tasks_json(url)
    except (importer.ImportFetchError, httpx.HTTPError):
        raise HTTPException(status_code=502, detail="Failed to fetch tasks") from None
    except importer.ImportPayloadError:
        raise HTTPException(status_code=422, detail="Invalid task payload") from None

    if not isinstance(raw_items, list) or len(raw_items) > importer.MAX_TASKS:
        raise HTTPException(status_code=422, detail="Invalid task payload")
    try:
        items = [TaskCreate.model_validate(item) for item in raw_items]
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid task payload") from None
    ids = [item.id for item in items]
    if len(set(ids)) != len(ids) or any(store.get(i) is not None for i in ids):
        raise HTTPException(status_code=422, detail="Duplicate task id in import")

    for item in items:
        store.add(item)
    return TaskImportResult(imported=len(items))


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task by id."""
    task = store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
