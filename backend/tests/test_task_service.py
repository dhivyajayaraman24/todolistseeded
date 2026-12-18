"""Service-level task contract tests."""

from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from sqlalchemy import create_engine, select

from api.accounts import create_auth_schema, provision_account
from api.task_repository import TaskRepository, create_task_schema, task_table
from api.task_service import (
    BlankTaskTitle,
    TaskCreateRequest,
    TaskService,
    TaskStatusRequest,
)


def _sqlite_engine(path: str):
    return create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
        future=True,
    )


class TaskServiceTests(TestCase):
    """Task service invariants independent of HTTP response mapping."""

    def setUp(self) -> None:
        self.database_dir = TemporaryDirectory()
        self.engine = _sqlite_engine(f"{self.database_dir.name}/tasks.db")
        create_auth_schema(self.engine)
        create_task_schema(self.engine)
        password = uuid4().hex
        self.account = provision_account(
            email="owner@example.com",
            password=password,
            engine=self.engine,
        )
        self.service = TaskService(TaskRepository(self.engine))

    def tearDown(self) -> None:
        self.engine.dispose()
        self.database_dir.cleanup()

    def test_rejects_whitespace_titles_and_keeps_explicit_status_order(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies whitespace-only titles are rejected, tasks use
        explicit open/done statuses, and creation ordering is immutable.
        """

        with self.assertRaises(BlankTaskTitle):
            self.service.create_task(
                account_id=self.account.id,
                payload=TaskCreateRequest(
                    title=" \t\n ",
                    creation_request_id="blank-title",
                ),
            )

        first, first_created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="  First service task  ",
                creation_request_id="service-request-1",
            ),
        )
        second, second_created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Second service task",
                creation_request_id="service-request-2",
            ),
        )
        completed = self.service.update_status(
            account_id=self.account.id,
            task_id=first.id,
            payload=TaskStatusRequest(status="done"),
        )
        reopened = self.service.update_status(
            account_id=self.account.id,
            task_id=first.id,
            payload=TaskStatusRequest(status="open"),
        )
        tasks = self.service.list_tasks(self.account.id)

        self.assertTrue(first_created)
        self.assertTrue(second_created)
        self.assertEqual(first.title, "First service task")
        self.assertEqual(first.status, "open")
        self.assertEqual(second.status, "open")
        self.assertEqual(completed.status, "done")
        self.assertEqual(reopened.status, "open")
        self.assertEqual(completed.creation_order, first.creation_order)
        self.assertEqual(reopened.creation_order, first.creation_order)
        self.assertEqual([task.id for task in tasks], [second.id, first.id])

    def test_replays_current_record_and_allows_duplicate_titles_on_new_ids(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies request-id replay returns the current saved record and
        duplicate titles are allowed when creation ids differ.
        """

        original, created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Same title",
                creation_request_id="stable-request",
            ),
        )
        completed = self.service.update_status(
            account_id=self.account.id,
            task_id=original.id,
            payload=TaskStatusRequest(status="done"),
        )
        replayed, replay_created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="  Same title  ",
                creation_request_id="stable-request",
            ),
        )
        duplicate, duplicate_created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Same title",
                creation_request_id="new-request",
            ),
        )

        with self.engine.connect() as connection:
            rows = connection.execute(select(task_table)).all()

        self.assertTrue(created)
        self.assertTrue(duplicate_created)
        self.assertFalse(replay_created)
        self.assertEqual(completed.status, "done")
        self.assertEqual(replayed.id, original.id)
        self.assertEqual(replayed.status, "done")
        self.assertNotEqual(duplicate.id, original.id)
        self.assertEqual(len(rows), 2)

    def test_concurrent_same_creation_id_commits_one_open_task(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies concurrent same-id creation requests converge on one
        committed task while preserving the open status and order.
        """

        def create_same_task() -> tuple[str, bool, str]:
            service = TaskService(TaskRepository(self.engine))
            task, created = service.create_task(
                account_id=self.account.id,
                payload=TaskCreateRequest(
                    title="Concurrent task",
                    creation_request_id="concurrent-request",
                ),
            )
            return task.id, created, task.creation_order

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: create_same_task(), range(2)))

        with self.engine.connect() as connection:
            rows = connection.execute(select(task_table)).all()

        task_ids = {result[0] for result in results}
        creation_orders = {result[2] for result in results}
        self.assertEqual(len(task_ids), 1)
        self.assertEqual(len(creation_orders), 1)
        self.assertEqual(sorted(result[1] for result in results), [False, True])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]._mapping["status"], "open")
