"""Task API validation and response mapping."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from api.task_repository import (
    TASK_STATUS_DONE,
    TASK_STATUS_OPEN,
    TaskCreationConflict,
    TaskNotFound,
    TaskRecord,
    TaskRepository,
    TaskStorageError,
)

TaskStatus = Literal["open", "done"]


class TaskCreateRequest(BaseModel):
    """Payload for task creation."""

    title: str = Field(max_length=500)
    creation_request_id: str = Field(min_length=1, max_length=128)


class TaskStatusRequest(BaseModel):
    """Payload for explicit status updates."""

    status: TaskStatus


class TaskResponse(BaseModel):
    """Task representation returned by the ARD task API."""

    id: str
    title: str
    status: TaskStatus
    creation_order: str


class BlankTaskTitle(ValueError):
    """Raised when a normalized task title is empty."""


def normalize_title(title: str) -> str:
    """Trim surrounding UI whitespace and reject blank titles."""

    normalized = title.strip()
    if not normalized:
        raise BlankTaskTitle()

    return normalized


def task_response(record: TaskRecord) -> TaskResponse:
    """Convert a committed repository record into an API response."""

    return TaskResponse(
        id=record.id,
        title=record.title,
        status=record.status,
        creation_order=record.creation_order,
    )


class TaskService:
    """Business operations for account-scoped tasks."""

    def __init__(self, repository: TaskRepository | None = None) -> None:
        self._repository = repository or TaskRepository()

    def list_tasks(self, account_id: str) -> list[TaskResponse]:
        """Return tasks visible to an authenticated account."""

        records = self._repository.list_tasks(account_id)
        return [task_response(record) for record in records]

    def create_task(
        self,
        *,
        account_id: str,
        payload: TaskCreateRequest,
    ) -> tuple[TaskResponse, bool]:
        """Create a task or replay a matching prior request id."""

        title = normalize_title(payload.title)
        record, created = self._repository.create_task(
            account_id=account_id,
            title=title,
            creation_request_id=payload.creation_request_id,
        )
        return task_response(record), created

    def update_status(
        self,
        *,
        account_id: str,
        task_id: str,
        payload: TaskStatusRequest,
    ) -> TaskResponse:
        """Persist an explicit status target."""

        record = self._repository.update_status(
            account_id=account_id,
            task_id=task_id,
            status=payload.status,
        )
        return task_response(record)


__all__ = [
    "TASK_STATUS_DONE",
    "TASK_STATUS_OPEN",
    "BlankTaskTitle",
    "TaskCreateRequest",
    "TaskCreationConflict",
    "TaskNotFound",
    "TaskResponse",
    "TaskService",
    "TaskStatusRequest",
    "TaskStorageError",
]
