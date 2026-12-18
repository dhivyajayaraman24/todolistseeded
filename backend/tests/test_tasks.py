"""Tests for TASK-001 persisted task behavior."""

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
        for engine_patch in reversed(self.engine_patches):
            engine_patch.stop()
        sign_in_throttle.reset()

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
