"""Task routes backed by committed account-scoped persistence."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.auth import CurrentAccount, trusted_origin
from api.task_service import (
    BlankTaskTitle,
    TaskCreateRequest,
    TaskCreationConflict,
    TaskNotFound,
    TaskResponse,
    TaskService,
    TaskStatusRequest,
    TaskStorageError,
)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _service_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Task storage is unavailable.",
    )


def _blank_title_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=[
            {
                "loc": ["body", "title"],
                "msg": "Title cannot be blank.",
                "type": "value_error",
            },
        ],
    )


def task_service() -> TaskService:
    """Provide the task service for route dependency overrides."""

    return TaskService()


TaskServiceDependency = Annotated[TaskService, Depends(task_service)]


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    account: CurrentAccount,
    service: TaskServiceDependency,
) -> list[TaskResponse]:
    """Return all account tasks ordered newest-first."""

    try:
        return service.list_tasks(account.id)
    except TaskStorageError as exc:
        raise _service_unavailable() from exc


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(trusted_origin)],
)
def create_task(
    payload: TaskCreateRequest,
    response: Response,
    account: CurrentAccount,
    service: TaskServiceDependency,
) -> TaskResponse:
    """Create a task or replay an exact creation request."""

    try:
        task, created = service.create_task(
            account_id=account.id,
            payload=payload,
        )
    except BlankTaskTitle as exc:
        raise _blank_title_error() from exc
    except TaskCreationConflict as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Creation request id already exists for another title.",
        ) from exc
    except TaskStorageError as exc:
        raise _service_unavailable() from exc

    if not created:
        response.status_code = status.HTTP_200_OK

    return task


@router.put(
    "/{task_id}/status",
    response_model=TaskResponse,
    dependencies=[Depends(trusted_origin)],
)
def update_task_status(
    task_id: str,
    payload: TaskStatusRequest,
    account: CurrentAccount,
    service: TaskServiceDependency,
) -> TaskResponse:
    """Persist the requested task status for the authenticated account."""

    try:
        return service.update_status(
            account_id=account.id,
            task_id=task_id,
            payload=payload,
        )
    except TaskNotFound as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND) from exc
    except TaskStorageError as exc:
        raise _service_unavailable() from exc
