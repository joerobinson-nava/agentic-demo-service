"""Domain models for the demo task service."""

from enum import StrEnum

from pydantic import BaseModel, Field


class Status(StrEnum):
    """Lifecycle state of a task."""

    todo = "todo"
    in_progress = "in_progress"
    done = "done"


class TaskCreate(BaseModel):
    """Payload accepted when creating a task."""

    id: int
    title: str
    status: Status = Status.todo


class Task(BaseModel):
    """A task stored by the service."""

    id: int
    title: str
    status: Status


class TaskExportRequest(BaseModel):
    """Payload for exporting tasks; `path` is relative to the export directory."""

    path: str = Field(min_length=1, max_length=255)


class TaskExportResult(BaseModel):
    """Outcome of a task export."""

    path: str
    count: int
