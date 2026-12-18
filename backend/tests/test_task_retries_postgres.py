"""Task retry fault-injection tests."""

import os
from datetime import UTC, datetime
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from sqlalchemy import create_engine, delete, select
from sqlalchemy.pool import NullPool

from api.accounts import (
    account_table,
    create_auth_schema,
    provision_account,
    session_table,
)
from api.audit import audit_table
from api.task_repository import (
    TASK_STATUS_DONE,
    TASK_STATUS_OPEN,
    TaskRepository,
    TaskStorageError,
    create_task_schema,
    task_table,
)
from api.task_service import TaskCreateRequest, TaskService, TaskStatusRequest

POSTGRES_TEST_URL = os.getenv("TEST_POSTGRES_DATABASE_URL")


class FailBeforeCommitRepository:
    """Repository double that fails without touching storage."""

    def create_task(self, **kwargs):
        _ = kwargs
        raise TaskStorageError

    def update_status(self, **kwargs):
        _ = kwargs
        raise TaskStorageError


class DropResponseAfterCommitRepository:
    """Repository double that commits through the real repository then fails."""

    def __init__(self, repository: TaskRepository) -> None:
        self._repository = repository

    def create_task(self, **kwargs):
        self._repository.create_task(**kwargs)
        raise TaskStorageError

    def update_status(self, **kwargs):
        self._repository.update_status(**kwargs)
        raise TaskStorageError


class TaskRetryPostgresTests(TestCase):
    """Retry semantics against isolated durable task storage."""

    def setUp(self) -> None:
        self.database_dir = None
        self.database_url = POSTGRES_TEST_URL
        if self.database_url is None:
            self.database_dir = TemporaryDirectory()
            self.database_url = (
                f"sqlite:///{self.database_dir.name}/task-retries.db"
            )

        self.engine = self._create_engine()
        create_auth_schema(self.engine)
        create_task_schema(self.engine)
        self._clear_database()
        password = uuid4().hex
        self.account = provision_account(
            email="owner@example.com",
            password=password,
            engine=self.engine,
        )
        self.repository = TaskRepository(self.engine)
        self.service = TaskService(self.repository)

    def tearDown(self) -> None:
        self._clear_database()
        self.engine.dispose()
        if self.database_dir is not None:
            self.database_dir.cleanup()

    def _create_engine(self):
        if self.database_url == POSTGRES_TEST_URL:
            return create_engine(
                self.database_url,
                future=True,
                poolclass=NullPool,
            )

        return create_engine(
            self.database_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

    def _clear_database(self) -> None:
        with self.engine.begin() as connection:
            connection.execute(delete(task_table))
            connection.execute(delete(session_table))
            connection.execute(delete(audit_table))
            connection.execute(delete(account_table))

    def _service_with_repository(self, repository) -> TaskService:
        return TaskService(repository)

    def _create_open_task(self, request_id: str = "seed-request"):
        task, created = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Retry status task",
                creation_request_id=request_id,
            ),
        )
        self.assertTrue(created)
        return task

    def _assert_single_ordered_task(self, expected_status: str) -> None:
        records = self.service.list_tasks(self.account.id)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].status, expected_status)
        self.assertGreater(int(records[0].creation_order), 0)

    def test_add_retry_after_definite_failure_commits_one_ordered_task(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies add retry after a pre-commit failure
        creates one open task with a durable ordering value.
        """

        failing_service = self._service_with_repository(
            FailBeforeCommitRepository(),
        )
        payload = TaskCreateRequest(
            title="Retry add task",
            creation_request_id="add-before-commit",
        )

        with self.assertRaises(TaskStorageError):
            failing_service.create_task(
                account_id=self.account.id,
                payload=payload,
            )
        task, created = self.service.create_task(
            account_id=self.account.id,
            payload=payload,
        )

        self.assertTrue(created)
        self.assertEqual(task.status, TASK_STATUS_OPEN)
        self._assert_single_ordered_task(TASK_STATUS_OPEN)

    def test_add_retry_after_lost_response_replays_committed_task(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies add retry after a dropped committed response
        returns the already saved task without duplicating it.
        """

        failing_service = self._service_with_repository(
            DropResponseAfterCommitRepository(self.repository),
        )
        payload = TaskCreateRequest(
            title="Lost response add task",
            creation_request_id="add-after-commit",
        )

        with self.assertRaises(TaskStorageError):
            failing_service.create_task(
                account_id=self.account.id,
                payload=payload,
            )
        task, created = self.service.create_task(
            account_id=self.account.id,
            payload=payload,
        )

        self.assertFalse(created)
        self.assertEqual(task.title, "Lost response add task")
        self._assert_single_ordered_task(TASK_STATUS_OPEN)

    def test_status_done_retry_handles_definite_and_lost_response_failures(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies retries for the open-to-done target after
        pre-commit failure and dropped committed response.
        """

        task = self._create_open_task("status-done-request")
        payload = TaskStatusRequest(status=TASK_STATUS_DONE)
        failing_service = self._service_with_repository(
            FailBeforeCommitRepository(),
        )

        with self.assertRaises(TaskStorageError):
            failing_service.update_status(
                account_id=self.account.id,
                task_id=task.id,
                payload=payload,
            )
        done_task = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=payload,
        )
        lost_service = self._service_with_repository(
            DropResponseAfterCommitRepository(self.repository),
        )
        with self.assertRaises(TaskStorageError):
            lost_service.update_status(
                account_id=self.account.id,
                task_id=task.id,
                payload=payload,
            )
        replayed = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=payload,
        )

        self.assertEqual(done_task.status, TASK_STATUS_DONE)
        self.assertEqual(replayed.status, TASK_STATUS_DONE)
        self.assertEqual(replayed.creation_order, task.creation_order)
        self._assert_single_ordered_task(TASK_STATUS_DONE)

    def test_status_open_retry_handles_definite_and_lost_response_failures(
        self,
    ) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies retries for the done-to-open target after
        pre-commit failure and dropped committed response.
        """

        task = self._create_open_task("status-open-request")
        done_task = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=TaskStatusRequest(status=TASK_STATUS_DONE),
        )
        payload = TaskStatusRequest(status=TASK_STATUS_OPEN)
        failing_service = self._service_with_repository(
            FailBeforeCommitRepository(),
        )

        with self.assertRaises(TaskStorageError):
            failing_service.update_status(
                account_id=self.account.id,
                task_id=task.id,
                payload=payload,
            )
        reopened = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=payload,
        )
        lost_service = self._service_with_repository(
            DropResponseAfterCommitRepository(self.repository),
        )
        with self.assertRaises(TaskStorageError):
            lost_service.update_status(
                account_id=self.account.id,
                task_id=task.id,
                payload=payload,
            )
        replayed = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=payload,
        )

        self.assertEqual(done_task.status, TASK_STATUS_DONE)
        self.assertEqual(reopened.status, TASK_STATUS_OPEN)
        self.assertEqual(replayed.status, TASK_STATUS_OPEN)
        self.assertEqual(replayed.creation_order, task.creation_order)
        self._assert_single_ordered_task(TASK_STATUS_OPEN)

    def test_reconnect_preserves_saved_records_and_ordering(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies saved task records remain ordered after a
        new engine reconnects to the same integration database.
        """

        first, _ = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Older persisted task",
                creation_request_id=f"reconnect-{uuid4().hex}",
            ),
        )
        second, _ = self.service.create_task(
            account_id=self.account.id,
            payload=TaskCreateRequest(
                title="Newer persisted task",
                creation_request_id=f"reconnect-{uuid4().hex}",
            ),
        )
        self.engine.dispose()
        reconnected = self._create_engine()
        try:
            records = TaskService(TaskRepository(reconnected)).list_tasks(
                self.account.id,
            )
        finally:
            reconnected.dispose()

        self.assertEqual([record.id for record in records], [second.id, first.id])
        self.assertEqual(
            [record.creation_order for record in records],
            [second.creation_order, first.creation_order],
        )
        self.assertGreater(
            int(second.creation_order),
            int(first.creation_order),
        )

    def test_status_update_timestamp_does_not_change_creation_order(self) -> None:
        """
        run_id=7c3cb6f2a7e64622a4a78652963a31bc task_id=TASK-004
        AC-008 verifies committed status updates do not alter creation order
        even when storage records a later update time.
        """

        task = self._create_open_task("timestamp-order-request")
        updated = self.service.update_status(
            account_id=self.account.id,
            task_id=task.id,
            payload=TaskStatusRequest(status=TASK_STATUS_DONE),
        )

        with self.engine.connect() as connection:
            row = connection.execute(
                select(task_table).where(task_table.c.id == task.id),
            ).first()

        self.assertEqual(updated.creation_order, task.creation_order)
        self.assertIsNotNone(row)
        self.assertLessEqual(
            row._mapping["created_at"].replace(tzinfo=UTC),
            datetime.now(UTC),
        )
