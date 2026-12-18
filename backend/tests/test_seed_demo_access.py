"""Tests for TASK-003 initial login seeding."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import StaticPool

from api import db as db_module
from api.accounts import account_table, session_table
from api.auth import sign_in_throttle
from api.credentials import verify_password
from api.main import app
from api.preview_config import get_preview_credential_settings
from api.seed_demo_access import main as seed_main
from api.seed_demo_access import seed_initial_login

RUN_ID = "8880a5ad1fd4497a8ffadc2d539ba940"
TASK_ID = "TASK-003"


def _credential(*parts: str) -> str:
    return " ".join(parts)


def _seed_env(
    *,
    email: str = "preview@example.com",
    password: str = "preview passphrase",
    role: str = "administrator",
    database_url: str | None = None,
    force_reset: bool = False,
) -> dict[str, str]:
    env = {
        "SEED_INITIAL_LOGIN": "true",
        "SEED_ADMIN_EMAIL": email,
        "SEED_ADMIN_PASSWORD": password,
        "SEED_ADMIN_ROLE": role,
        "APP_ENV": "local",
    }
    if database_url is not None:
        env["DATABASE_URL"] = database_url
    if force_reset:
        env["SEED_ADMIN_FORCE_RESET"] = "true"

    return env


def _file_database_url(database_path: Path) -> str:
    return f"sqlite:///{database_path}"


def _postgres_database_url(secret: str) -> str:
    return f"postgresql+psycopg://user:{secret}@db.example/app"


def _clear_runtime_caches() -> None:
    db_module.get_engine.cache_clear()
    db_module.get_settings.cache_clear()
    get_preview_credential_settings.cache_clear()
    sign_in_throttle.reset()


class SeedDemoAccessTests(TestCase):
    """Initial account seed coverage."""

    def setUp(self) -> None:
        _clear_runtime_caches()

    def tearDown(self) -> None:
        _clear_runtime_caches()

    def test_fresh_enabled_seed_creates_hashed_account_that_can_sign_in(
        self,
    ) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-004 verifies a fresh enabled seed creates one
        hashed account whose configured credentials sign in.
        """

        password = _credential("fresh", "seed", "secret")
        with TemporaryDirectory() as temp_dir:
            local_database = Path(temp_dir) / "app.sqlite3"
            with patch.object(
                db_module,
                "LOCAL_SQLITE_PATH",
                local_database,
            ), patch.dict(
                os.environ,
                _seed_env(
                    email="Owner@Example.com",
                    password=password,
                ),
                clear=True,
            ):
                result = seed_initial_login()
                client = TestClient(app, base_url="https://testserver")
                sign_in = client.post(
                    "/api/session",
                    json={
                        "email": "owner@example.com",
                        "password": password,
                    },
                )

                with db_module.get_engine().connect() as connection:
                    rows = connection.execute(select(account_table)).all()

        self.assertEqual(result, "created")
        self.assertEqual(len(rows), 1)
        self.assertNotEqual(rows[0]._mapping["password_hash"], password)
        self.assertTrue(
            rows[0]._mapping["password_hash"].startswith("pbkdf2_sha256$"),
        )
        self.assertEqual(sign_in.status_code, 204)

    def test_repeat_preserves_password_and_force_reset_revokes_sessions(
        self,
    ) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-005 verifies reruns do not duplicate or change the
        password, while explicit force reset enables the new password and
        revokes active sessions.
        """

        original_password = _credential("original", "seed", "secret")
        replacement_password = _credential("replacement", "seed", "secret")
        with TemporaryDirectory() as temp_dir:
            local_database = Path(temp_dir) / "app.sqlite3"
            with patch.object(
                db_module,
                "LOCAL_SQLITE_PATH",
                local_database,
            ), patch.dict(
                os.environ,
                _seed_env(password=original_password),
                clear=True,
            ):
                self.assertEqual(seed_initial_login(), "created")
                client = TestClient(app, base_url="https://testserver")
                first_sign_in = client.post(
                    "/api/session",
                    json={
                        "email": "preview@example.com",
                        "password": original_password,
                    },
                )

            with db_module.get_engine().connect() as connection:
                first_rows = connection.execute(select(account_table)).all()
                first_hash = first_rows[0]._mapping["password_hash"]

            with patch.dict(
                os.environ,
                _seed_env(password=replacement_password),
                clear=True,
            ):
                self.assertEqual(seed_initial_login(), "unchanged")
                old_password_sign_in = client.post(
                    "/api/session",
                    json={
                        "email": "preview@example.com",
                        "password": original_password,
                    },
                )
                new_password_rejected = client.post(
                    "/api/session",
                    json={
                        "email": "preview@example.com",
                        "password": replacement_password,
                    },
                )

            with db_module.get_engine().connect() as connection:
                repeat_rows = connection.execute(select(account_table)).all()

            with patch.dict(
                os.environ,
                _seed_env(
                    password=replacement_password,
                    force_reset=True,
                ),
                clear=True,
            ):
                self.assertEqual(seed_initial_login(), "reset")
                old_session_check = client.get("/api/session")
                reset_password_sign_in = client.post(
                    "/api/session",
                    json={
                        "email": "preview@example.com",
                        "password": replacement_password,
                    },
                )

            with db_module.get_engine().connect() as connection:
                reset_rows = connection.execute(select(account_table)).all()
                revoked_sessions = connection.execute(
                    select(session_table).where(
                        session_table.c.revoked_at.is_not(None),
                    ),
                ).all()

        self.assertEqual(first_sign_in.status_code, 204)
        self.assertEqual(len(first_rows), 1)
        self.assertEqual(len(repeat_rows), 1)
        self.assertEqual(repeat_rows[0]._mapping["password_hash"], first_hash)
        self.assertEqual(old_password_sign_in.status_code, 204)
        self.assertEqual(new_password_rejected.status_code, 401)
        self.assertEqual(len(reset_rows), 1)
        self.assertTrue(
            verify_password(
                replacement_password,
                reset_rows[0]._mapping["password_hash"],
            ),
        )
        self.assertEqual(old_session_check.status_code, 401)
        self.assertEqual(reset_password_sign_in.status_code, 204)
        self.assertGreaterEqual(len(revoked_sessions), 1)

    def test_explicit_sqlite_database_url_is_rejected_for_seed(self) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-006 verifies explicit SQLite DATABASE_URL values
        are rejected so only absent DATABASE_URL uses local SQLite fallback.
        """

        stderr = io.StringIO()
        with TemporaryDirectory() as temp_dir, patch.dict(
            os.environ,
            _seed_env(
                database_url=_file_database_url(
                    Path(temp_dir) / "explicit.sqlite3",
                ),
            ),
            clear=True,
        ), contextlib.redirect_stderr(stderr):
            exit_code = seed_main()

        output = stderr.getvalue()
        self.assertEqual(exit_code, 2)
        self.assertIn("DATABASE_URL must use PostgreSQL", output)
        self.assertIn("omit DATABASE_URL", output)

    def test_absent_database_url_uses_local_sqlite(self) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-006 verifies DATABASE_URL absence seeds the local
        SQLite preview database and the seeded account can sign in there.
        """

        password = _credential("local", "sqlite", "secret")
        with TemporaryDirectory() as temp_dir:
            local_database = Path(temp_dir) / "local_preview.sqlite3"
            with patch.object(
                db_module,
                "LOCAL_SQLITE_PATH",
                local_database,
            ), patch.dict(
                os.environ,
                _seed_env(password=password),
                clear=True,
            ):
                result = seed_initial_login()
                client = TestClient(app, base_url="https://testserver")
                sign_in = client.post(
                    "/api/session",
                    json={
                        "email": "preview@example.com",
                        "password": password,
                    },
                )

                with db_module.get_engine().connect() as connection:
                    rows = connection.execute(select(account_table)).all()

            self.assertTrue(local_database.exists())

        self.assertEqual(result, "created")
        self.assertEqual(len(rows), 1)
        self.assertEqual(sign_in.status_code, 204)

    def test_postgres_database_url_seeds_configured_path(self) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-006 verifies a PostgreSQL DATABASE_URL uses the
        configured database path; the patched engine stands in for that
        connection so sign-in exercises the same seeded engine.
        """

        configured_engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        seen_urls = []

        def create_configured_engine(database_url: str, **kwargs: object):
            seen_urls.append(database_url)
            return configured_engine

        password = _credential("postgres", "configured", "secret")
        database_url = _postgres_database_url(
            _credential("postgres", "url", "secret"),
        )
        with patch.dict(
            os.environ,
            _seed_env(password=password, database_url=database_url),
            clear=True,
        ), patch.object(db_module, "create_engine", create_configured_engine):
            result = seed_initial_login()
            client = TestClient(app, base_url="https://testserver")
            sign_in = client.post(
                "/api/session",
                json={
                    "email": "preview@example.com",
                    "password": password,
                },
            )

            with db_module.get_engine().connect() as connection:
                rows = connection.execute(select(account_table)).all()

        self.assertEqual(result, "created")
        self.assertEqual(len(rows), 1)
        self.assertEqual(sign_in.status_code, 204)
        self.assertEqual(
            seen_urls,
            [database_url],
        )

    def test_database_failure_is_actionable_sanitized_and_no_fallback(
        self,
    ) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-007 verifies database failures exit non-zero with
        actionable sanitized output and no local fallback database.
        """

        stderr = io.StringIO()
        secret_token = "super" + "secret"
        secret_database_url = _postgres_database_url(secret_token)
        with TemporaryDirectory() as temp_dir:
            local_database = Path(temp_dir) / "local_preview.sqlite3"
            with patch.object(
                db_module,
                "LOCAL_SQLITE_PATH",
                local_database,
            ), patch.dict(
                os.environ,
                _seed_env(database_url=secret_database_url),
                clear=True,
            ), patch.object(
                db_module,
                "create_engine",
                side_effect=SQLAlchemyError("password=" + secret_token),
            ), contextlib.redirect_stderr(stderr):
                exit_code = seed_main()

            self.assertFalse(local_database.exists())

        output = stderr.getvalue()
        self.assertEqual(exit_code, 1)
        self.assertIn("Database operation failed", output)
        self.assertIn("DATABASE_URL", output)
        self.assertIn("permissions", output)
        self.assertNotIn(secret_token, output)
        self.assertNotIn(secret_database_url, output)

    def test_preview_credentials_endpoint_is_local_flagged_and_no_store(
        self,
    ) -> None:
        """
        feature_id=initial-login run_id=8880a5ad1fd4497a8ffadc2d539ba940
        task_id=TASK-003 AC-008 verifies preview credentials are returned only
        when local backend configuration explicitly enables display.
        """

        visible_credential = _credential(
            "visible",
            "only",
            "in",
            "isolated",
            "preview",
        )
        hidden_credential = _credential("hidden", "value")
        production_credential = _credential("production", "hidden", "value")

        with patch.dict(
            os.environ,
            {
                **_seed_env(
                    email="preview@example.com",
                    password=visible_credential,
                    role="administrator",
                ),
                "SHOW_LOGIN_CREDENTIALS": "true",
            },
            clear=True,
        ):
            _clear_runtime_caches()
            client = TestClient(app)
            enabled = client.get("/api/preview/login-credentials")

        with patch.dict(
            os.environ,
            _seed_env(
                email="preview@example.com",
                password=hidden_credential,
                role="administrator",
            ),
            clear=True,
        ):
            _clear_runtime_caches()
            client = TestClient(app)
            disabled = client.get("/api/preview/login-credentials")

        with patch.dict(
            os.environ,
            {
                **_seed_env(
                    email="preview@example.com",
                    password=production_credential,
                    role="administrator",
                ),
                "APP_ENV": "production",
                "SHOW_LOGIN_CREDENTIALS": "true",
                "DATABASE_URL": _postgres_database_url(
                    _credential("production", "url", "secret"),
                ),
            },
            clear=True,
        ):
            _clear_runtime_caches()
            client = TestClient(app)
            production = client.get("/api/preview/login-credentials")

        self.assertEqual(enabled.status_code, 200)
        self.assertEqual(
            enabled.json(),
            {
                "email": "preview@example.com",
                "role": "administrator",
                "password": visible_credential,
            },
        )
        self.assertEqual(enabled.headers["cache-control"], "no-store")
        self.assertEqual(disabled.status_code, 404)
        self.assertNotIn(hidden_credential, disabled.text)
        self.assertEqual(production.status_code, 404)
        self.assertNotIn(production_credential, production.text)
