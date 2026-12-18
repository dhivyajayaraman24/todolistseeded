"""Task API contract, security and account-scope tests."""

from dataclasses import dataclass
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

import pytest
from fastapi import HTTPException, status
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine

from api.accounts import create_auth_schema, provision_account
from api.auth import NO_STORE_HEADERS, current_account, sign_in_throttle
from api.main import app
from api.task_repository import TaskRepository, create_task_schema
from api.task_service import TaskService
from api.tasks import task_service

TASK_FIELDS = {"id", "title", "status", "creation_order"}
ASSERTIONS = TestCase()


@dataclass(frozen=True)
class _TestAccount:
    """Minimal account identity returned by dependency overrides."""

    id: str


@pytest.fixture
def anyio_backend() -> str:
    """Run async API contract tests on asyncio."""

    return "asyncio"


@pytest.fixture
def api_context():
    """Provide isolated task storage through FastAPI dependency overrides."""

    database_dir = TemporaryDirectory()
    engine = create_engine(
        f"sqlite:///{database_dir.name}/tasks-api.db",
        connect_args={"check_same_thread": False},
        future=True,
    )
    create_auth_schema(engine)
    create_task_schema(engine)
    password = uuid4().hex
    account = provision_account(
        email="owner@example.com",
        password=password,
        engine=engine,
    )
    service = TaskService(TaskRepository(engine))

    app.dependency_overrides[current_account] = (
        lambda: _TestAccount(id=account.id)
    )
    app.dependency_overrides[task_service] = lambda: service
    sign_in_throttle.reset()

    try:
        yield {
            "account": account,
            "engine": engine,
            "service": service,
        }
    finally:
        app.dependency_overrides.clear()
        sign_in_throttle.reset()
        engine.dispose()
        database_dir.cleanup()


@pytest.fixture
async def client(api_context):
    """Create an async same-origin HTTP client for the FastAPI app."""

    _ = api_context
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as async_client:
        yield async_client


def _assert_no_store_safe_error(response, expected_code: str) -> None:
    ASSERTIONS.assertEqual(response.headers["cache-control"], "no-store")
    ASSERTIONS.assertIn("x-correlation-id", response.headers)
    ASSERTIONS.assertEqual(response.json()["code"], expected_code)
    ASSERTIONS.assertNotIn("owner@example.com", response.text)
    ASSERTIONS.assertNotIn("https://attacker.example", response.text)


@pytest.mark.anyio
async def test_request_response_shapes_replay_collision_and_validation(
    client,
) -> None:
    """
    run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
    AC-008 verifies list shape/order, request/response fields, unknown ID,
    invalid status, request-id replay, collision and safe validation.
    """

    first_response = await client.post(
        "/api/tasks",
        json={
            "title": "  First API task  ",
            "creation_request_id": "api-request-1",
        },
    )
    second_response = await client.post(
        "/api/tasks",
        json={
            "title": "Second API task",
            "creation_request_id": "api-request-2",
        },
    )
    first_task = first_response.json()
    second_task = second_response.json()
    done_response = await client.put(
        f"/api/tasks/{first_task['id']}/status",
        json={"status": "done"},
    )
    replay_response = await client.post(
        "/api/tasks",
        json={
            "title": "First API task",
            "creation_request_id": "api-request-1",
        },
    )
    collision_response = await client.post(
        "/api/tasks",
        json={
            "title": "Changed API task",
            "creation_request_id": "api-request-1",
        },
    )
    blank_response = await client.post(
        "/api/tasks",
        json={
            "title": " ",
            "creation_request_id": "api-blank",
        },
    )
    invalid_status_response = await client.put(
        f"/api/tasks/{first_task['id']}/status",
        json={"status": "blocked"},
    )
    missing_response = await client.put(
        "/api/tasks/not-owned/status",
        json={"status": "done"},
    )
    list_response = await client.get("/api/tasks")

    ASSERTIONS.assertEqual(
        first_response.status_code,
        status.HTTP_201_CREATED,
    )
    ASSERTIONS.assertEqual(
        second_response.status_code,
        status.HTTP_201_CREATED,
    )
    ASSERTIONS.assertEqual(set(first_task), TASK_FIELDS)
    ASSERTIONS.assertEqual(first_task["title"], "First API task")
    ASSERTIONS.assertEqual(first_task["status"], "open")
    ASSERTIONS.assertEqual(done_response.status_code, status.HTTP_200_OK)
    ASSERTIONS.assertEqual(done_response.json()["status"], "done")
    ASSERTIONS.assertEqual(replay_response.status_code, status.HTTP_200_OK)
    ASSERTIONS.assertEqual(replay_response.json()["id"], first_task["id"])
    ASSERTIONS.assertEqual(replay_response.json()["status"], "done")
    ASSERTIONS.assertEqual(
        collision_response.status_code,
        status.HTTP_409_CONFLICT,
    )
    ASSERTIONS.assertEqual(
        blank_response.status_code,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
    ASSERTIONS.assertEqual(blank_response.json()["field"], "title")
    ASSERTIONS.assertEqual(
        invalid_status_response.status_code,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
    ASSERTIONS.assertEqual(
        invalid_status_response.json()["field"],
        "status",
    )
    ASSERTIONS.assertEqual(
        missing_response.status_code,
        status.HTTP_404_NOT_FOUND,
    )
    ASSERTIONS.assertEqual(
        [task["id"] for task in list_response.json()],
        [
            second_task["id"],
            first_task["id"],
        ],
    )
    ASSERTIONS.assertGreater(
        int(second_task["creation_order"]),
        int(first_task["creation_order"]),
    )


@pytest.mark.anyio
async def test_account_scope_missing_sessions_origin_guard_and_safe_headers(
    client,
    api_context,
) -> None:
    """
    run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
    AC-008 verifies account scope, missing/expired sessions, untrusted
    origin rejection, no-store responses and safe telemetry.
    """

    owner_id = api_context["account"].id
    create_response = await client.post(
        "/api/tasks",
        json={
            "title": "Scoped task",
            "creation_request_id": "scope-request",
        },
    )
    task_id = create_response.json()["id"]

    app.dependency_overrides[current_account] = (
        lambda: _TestAccount(id="other-account")
    )
    other_list = await client.get("/api/tasks")
    other_status = await client.put(
        f"/api/tasks/{task_id}/status",
        json={"status": "done"},
    )

    app.dependency_overrides.pop(current_account, None)
    missing_session = await client.get("/api/tasks")

    def expired_session_rejection():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers=NO_STORE_HEADERS,
        )

    app.dependency_overrides[current_account] = expired_session_rejection
    expired_session = await client.get("/api/tasks")

    app.dependency_overrides[current_account] = (
        lambda: _TestAccount(id=owner_id)
    )
    untrusted_origin = await client.post(
        "/api/tasks",
        headers={
            "Origin": "https://attacker.example",
            "X-Correlation-ID": "safe-correlation-1",
        },
        json={
            "title": "Should not save",
            "creation_request_id": "blocked-origin",
        },
    )

    ASSERTIONS.assertEqual(other_list.status_code, status.HTTP_200_OK)
    ASSERTIONS.assertEqual(other_list.json(), [])
    ASSERTIONS.assertEqual(
        other_status.status_code,
        status.HTTP_404_NOT_FOUND,
    )
    ASSERTIONS.assertEqual(
        missing_session.status_code,
        status.HTTP_401_UNAUTHORIZED,
    )
    _assert_no_store_safe_error(missing_session, "unauthorized")
    ASSERTIONS.assertEqual(
        expired_session.status_code,
        status.HTTP_401_UNAUTHORIZED,
    )
    _assert_no_store_safe_error(expired_session, "unauthorized")
    ASSERTIONS.assertEqual(
        untrusted_origin.status_code,
        status.HTTP_403_FORBIDDEN,
    )
    _assert_no_store_safe_error(untrusted_origin, "forbidden")
    ASSERTIONS.assertEqual(
        untrusted_origin.headers["x-correlation-id"],
        "safe-correlation-1",
    )
