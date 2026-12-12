"""FastAPI application for the demo task service.

Demo seams for the agentic platform:
- `GET /tasks` has no `status` filter yet (target for AGENTDEV-1).
- `POST /tasks` does not handle a duplicate id, so it returns 500 today
  (target for AGENTDEV-2).
"""

from fastapi import FastAPI, HTTPException

from app.models import TASK_STATUSES, Task, TaskCreate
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


# Must stay before `/tasks/{task_id}` so "summary" is not parsed as a task id.
@app.get("/tasks/summary", response_model=dict[str, int])
def task_summary() -> dict[str, int]:
    """Return the number of tasks per status, plus the total."""
    counts = dict.fromkeys(TASK_STATUSES, 0)
    tasks = store.list()
    for task in tasks:
        counts[task.status.value] += 1
    counts["total"] = len(tasks)
    return counts


@app.get("/tasks/{task_id}", response_model=Task)
def get_task(task_id: int) -> Task:
    """Return a single task by id."""
    task = store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
