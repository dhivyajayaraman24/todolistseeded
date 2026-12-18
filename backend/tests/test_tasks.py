"""Tests for persisted task API behavior."""

from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from api.accounts import create_auth_schema, provision_account
from api.auth import sign_in_throttle
from api.main import app
from api.task_repository import create_task_schema, task_table
from api.task_service import TaskStorageError
from api.tasks import task_service

TASK_FIELDS = {"id", "title", "status", "creation_order"}


def _memory_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )


class TaskRouteTests(TestCase):
    """Persisted task API contract coverage."""

    def setUp(self) -> None:
        self.engine = _memory_engine()
        create_auth_schema(self.engine)
        create_task_schema(self.engine)
        sign_in_throttle.reset()
        self.engine_patches = [
            patch("api.auth.get_engine", return_value=self.engine),
            patch("api.accounts.get_engine", return_value=self.engine),
            patch("api.task_repository.get_engine", return_value=self.engine),
        ]
        for engine_patch in self.engine_patches:
            engine_patch.start()

        self.client = TestClient(app, base_url="https://testserver")
        self.password = uuid4().hex
        provision_account(
            email="owner@example.com",
            password=self.password,
            engine=self.engine,
        )
        response = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": self.password,
            },
        )
        self.assertEqual(response.status_code, 204)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        for engine_patch in reversed(self.engine_patches):
            engine_patch.stop()
        sign_in_throttle.reset()

    def assert_task_response_contract(
        self,
        response,
        expected_status: int,
    ) -> dict[str, str]:
        self.assertEqual(response.status_code, expected_status)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("x-correlation-id", response.headers)
        task = response.json()
        self.assertEqual(set(task), TASK_FIELDS)
        self.assertIsInstance(task["creation_order"], str)
        return task

    def test_created_tasks_are_open_newest_first_and_keep_order_on_status(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-001
        AC-001 verifies new tasks are Open, newest-first, title-trimmed,
        and preserve title/order when completed and reopened.
        """

        first_response = self.client.post(
            "/api/tasks",
            json={
                "title": "  First task  ",
                "creation_request_id": "request-1",
            },
        )
        second_response = self.client.post(
            "/api/tasks",
            json={
                "title": "Second task",
                "creation_request_id": "request-2",
            },
        )
        list_response = self.client.get("/api/tasks")

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 201)
        first_task = first_response.json()
        second_task = second_response.json()
        self.assertEqual(first_task["title"], "First task")
        self.assertEqual(first_task["status"], "open")
        self.assertEqual(second_task["status"], "open")
        self.assertEqual(
            [task["id"] for task in list_response.json()],
            [second_task["id"], first_task["id"]],
        )

        done_response = self.client.put(
            f"/api/tasks/{first_task['id']}/status",
            json={"status": "done"},
        )
        reopened_response = self.client.put(
            f"/api/tasks/{first_task['id']}/status",
            json={"status": "open"},
        )
        final_list_response = self.client.get("/api/tasks")

        self.assertEqual(done_response.status_code, 200)
        self.assertEqual(done_response.json()["title"], "First task")
        self.assertEqual(
            done_response.json()["creation_order"],
            first_task["creation_order"],
        )
        self.assertEqual(reopened_response.status_code, 200)
        self.assertEqual(reopened_response.json()["status"], "open")
        self.assertEqual(
            reopened_response.json()["creation_order"],
            first_task["creation_order"],
        )
        self.assertEqual(
            [task["id"] for task in final_list_response.json()],
            [second_task["id"], first_task["id"]],
        )

    def test_creation_replay_conflict_and_repeated_status_are_idempotent(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-001
        AC-002 verifies exact request replay returns the saved task with
        current status, mismatched reuse is a 409 without mutation, and
        repeated desired status does not toggle.
        """

        created_response = self.client.post(
            "/api/tasks",
            json={
                "title": "Replay task",
                "creation_request_id": "stable-request",
            },
        )
        created_task = created_response.json()
        done_response = self.client.put(
            f"/api/tasks/{created_task['id']}/status",
            json={"status": "done"},
        )
        replay_response = self.client.post(
            "/api/tasks",
            json={
                "title": "  Replay task  ",
                "creation_request_id": "stable-request",
            },
        )
        conflict_response = self.client.post(
            "/api/tasks",
            json={
                "title": "Different title",
                "creation_request_id": "stable-request",
            },
        )
        repeated_status_response = self.client.put(
            f"/api/tasks/{created_task['id']}/status",
            json={"status": "done"},
        )
        list_response = self.client.get("/api/tasks")

        with self.engine.connect() as connection:
            rows = connection.execute(select(task_table)).all()

        self.assertEqual(created_response.status_code, 201)
        self.assertEqual(done_response.status_code, 200)
        self.assertEqual(replay_response.status_code, 200)
        self.assertEqual(replay_response.json()["id"], created_task["id"])
        self.assertEqual(replay_response.json()["status"], "done")
        self.assertEqual(conflict_response.status_code, 409)
        self.assertEqual(repeated_status_response.status_code, 200)
        self.assertEqual(repeated_status_response.json()["status"], "done")
        self.assertEqual(list_response.json()[0]["title"], "Replay task")
        self.assertEqual(list_response.json()[0]["status"], "done")
        self.assertEqual(len(rows), 1)

    def test_task_api_result_codes_and_records(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-002
        AC-003 verifies documented records and result codes for load,
        create, replay, conflict, validation, completion, and reopening.
        """

        empty_load_response = self.client.get("/api/tasks")
        create_response = self.client.post(
            "/api/tasks",
            headers={"X-Correlation-ID": "contract-123"},
            json={
                "title": "  Contract task  ",
                "creation_request_id": "contract-request",
            },
        )
        created_task = self.assert_task_response_contract(
            create_response,
            201,
        )
        complete_response = self.client.put(
            f"/api/tasks/{created_task['id']}/status",
            json={"status": "done"},
        )
        replay_response = self.client.post(
            "/api/tasks",
            json={
                "title": "Contract task",
                "creation_request_id": "contract-request",
            },
        )
        reopen_response = self.client.put(
            f"/api/tasks/{created_task['id']}/status",
            json={"status": "open"},
        )
        conflict_response = self.client.post(
            "/api/tasks",
            json={
                "title": "Other task",
                "creation_request_id": "contract-request",
            },
        )
        blank_title_response = self.client.post(
            "/api/tasks",
            json={
                "title": "   ",
                "creation_request_id": "blank-request",
            },
        )
        bad_status_response = self.client.put(
            f"/api/tasks/{created_task['id']}/status",
            json={"status": "archived"},
        )
        missing_task_response = self.client.put(
            "/api/tasks/unknown-task/status",
            json={"status": "done"},
        )
        load_response = self.client.get("/api/tasks")

        self.assertEqual(empty_load_response.status_code, 200)
        self.assertEqual(empty_load_response.json(), [])
        self.assertEqual(
            create_response.headers["x-correlation-id"],
            "contract-123",
        )
        self.assertEqual(created_task["title"], "Contract task")
        self.assertEqual(created_task["status"], "open")
        completed_task = self.assert_task_response_contract(
            complete_response,
            200,
        )
        replayed_task = self.assert_task_response_contract(
            replay_response,
            200,
        )
        reopened_task = self.assert_task_response_contract(
            reopen_response,
            200,
        )
        self.assertEqual(completed_task["status"], "done")
        self.assertEqual(replayed_task["status"], "done")
        self.assertEqual(reopened_task["status"], "open")
        self.assertEqual(replayed_task["id"], created_task["id"])
        self.assertEqual(
            reopened_task["creation_order"],
            created_task["creation_order"],
        )
        self.assertEqual(conflict_response.status_code, 409)
        self.assertEqual(conflict_response.json()["code"], "conflict")
        self.assertEqual(blank_title_response.status_code, 422)
        self.assertEqual(
            blank_title_response.json(),
            {
                "code": "validation_error",
                "message": "Enter a task title.",
                "field": "title",
            },
        )
        self.assertEqual(bad_status_response.status_code, 422)
        self.assertEqual(bad_status_response.json()["field"], "status")
        self.assertEqual(missing_task_response.status_code, 404)
        self.assertEqual(missing_task_response.json()["code"], "not_found")
        self.assertEqual(load_response.status_code, 200)
        self.assertEqual(load_response.json()[0]["id"], created_task["id"])
        self.assertEqual(set(load_response.json()[0]), TASK_FIELDS)

    def test_empty_list_is_not_failed_read(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-002
        AC-004 verifies an empty successful list returns [] while a failed
        read returns a typed retryable error instead of task data.
        """

        class FailingTaskService:
            def list_tasks(self, account_id: str) -> list[object]:
                _ = account_id
                raise TaskStorageError

        empty_response = self.client.get("/api/tasks")
        app.dependency_overrides[task_service] = FailingTaskService
        failed_response = self.client.get("/api/tasks")

        self.assertEqual(empty_response.status_code, 200)
        self.assertEqual(empty_response.headers["cache-control"], "no-store")
        self.assertEqual(empty_response.json(), [])
        self.assertEqual(failed_response.status_code, 503)
        self.assertEqual(failed_response.headers["cache-control"], "no-store")
        self.assertEqual(
            failed_response.json(),
            {
                "code": "persistence_error",
                "message": "Please retry.",
            },
        )
