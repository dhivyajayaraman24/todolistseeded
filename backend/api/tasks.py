"""Task routes backed by committed account-scoped persistence."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.responses import Response as StarletteResponse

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

NO_STORE_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}
CORRELATION_ID_HEADER = "X-Correlation-ID"


class TaskAPIRoute(APIRoute):
    """Apply task API cache and safe-error contracts consistently."""

    def get_route_handler(
        self,
    ) -> Callable[[Request], Awaitable[StarletteResponse]]:
        original_handler = super().get_route_handler()

        async def route_handler(request: Request) -> StarletteResponse:
            correlation_id = _correlation_id(request)
            try:
                response = await original_handler(request)
            except RequestValidationError as exc:
                return _validation_response(exc, correlation_id)
            except HTTPException as exc:
                return _http_error_response(exc, correlation_id)

            _set_contract_headers(response, correlation_id)
            return response

        return route_handler


router = APIRouter(
    prefix="/api/tasks",
    route_class=TaskAPIRoute,
    tags=["tasks"],
)


def _correlation_id(request: Request) -> str:
    value = request.headers.get(CORRELATION_ID_HEADER)
    if value is None:
        return uuid4().hex

    stripped = value.strip()
    if not stripped or len(stripped) > 128:
        return uuid4().hex

    allowed = set(
        "abcdefghijklmnopqrstuvwxyz"
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "0123456789"
        "-_.",
    )
    if any(character not in allowed for character in stripped):
        return uuid4().hex

    return stripped


def _set_contract_headers(
    response: StarletteResponse,
    correlation_id: str,
) -> None:
    response.headers.update(NO_STORE_HEADERS)
    response.headers[CORRELATION_ID_HEADER] = correlation_id


def _safe_error(
    *,
    code: str,
    message: str,
    field: str | None = None,
) -> dict[str, str]:
    payload = {
        "code": code,
        "message": message,
    }
    if field is not None:
        payload["field"] = field

    return payload


def _validation_error_for_field(field: str | None) -> dict[str, str]:
    if field == "title":
        return _safe_error(
            code="validation_error",
            field="title",
            message="Enter a task title.",
        )
    if field == "status":
        return _safe_error(
            code="validation_error",
            field="status",
            message="Choose open or done.",
        )
    if field == "creation_request_id":
        return _safe_error(
            code="validation_error",
            field="creation_request_id",
            message="Provide a creation request id.",
        )

    return _safe_error(
        code="validation_error",
        message="Provide a valid JSON request body.",
    )


def _validation_response(
    exc: RequestValidationError,
    correlation_id: str,
) -> JSONResponse:
    field = None
    for error in exc.errors():
        loc = error.get("loc", ())
        if isinstance(loc, (list, tuple)) and len(loc) > 1:
            candidate = loc[-1]
            if isinstance(candidate, str):
                field = candidate
                break

    return _contract_json_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_validation_error_for_field(field),
        correlation_id=correlation_id,
    )


def _http_error_response(
    exc: HTTPException,
    correlation_id: str,
) -> JSONResponse:
    if isinstance(exc.detail, dict):
        content = exc.detail
    elif exc.status_code == status.HTTP_401_UNAUTHORIZED:
        content = _safe_error(
            code="unauthorized",
            message="Sign in to continue.",
        )
    elif exc.status_code == status.HTTP_403_FORBIDDEN:
        content = _safe_error(
            code="forbidden",
            message="Request origin is not allowed.",
        )
    elif exc.status_code == status.HTTP_404_NOT_FOUND:
        content = _safe_error(
            code="not_found",
            message="Task was not found.",
        )
    elif exc.status_code == status.HTTP_409_CONFLICT:
        content = _safe_error(
            code="conflict",
            message="Creation request already used.",
        )
    elif exc.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY:
        content = _safe_error(
            code="validation_error",
            message="Provide a valid JSON request body.",
        )
    elif exc.status_code == status.HTTP_503_SERVICE_UNAVAILABLE:
        content = _safe_error(
            code="persistence_error",
            message="Please retry.",
        )
    else:
        content = _safe_error(
            code="request_error",
            message="Request could not be completed.",
        )

    return _contract_json_response(
        status_code=exc.status_code,
        content=content,
        correlation_id=correlation_id,
        headers=exc.headers,
    )


def _contract_json_response(
    *,
    status_code: int,
    content: dict[str, str],
    correlation_id: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    response_headers = dict(headers or {})
    response_headers.update(NO_STORE_HEADERS)
    response_headers[CORRELATION_ID_HEADER] = correlation_id
    return JSONResponse(
        status_code=status_code,
        content=content,
        headers=response_headers,
    )


def _service_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=_safe_error(
            code="persistence_error",
            message="Please retry.",
        ),
    )


def _blank_title_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=_validation_error_for_field("title"),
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
            detail=_safe_error(
                code="conflict",
                message="Creation request already used.",
            ),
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
