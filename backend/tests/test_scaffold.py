"""Tests for the TASK-001 same-origin scaffold."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

import api.main as main_module
from api.db import Settings, check_database_ready, resolve_database_url
from api.main import app


class ScaffoldRouteTests(TestCase):
    """Same-origin route coverage for the scaffold."""

    def test_health_routes_report_ready(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies both readiness routes return success.
        """

        with patch.object(
            main_module,
            "check_database_ready",
            return_value=True,
        ):
            client = TestClient(app)

            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/api/health").status_code, 200)

    def test_health_routes_report_unready(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies readiness routes fail closed when storage is down.
        """

        with patch.object(
            main_module,
            "check_database_ready",
            return_value=False,
        ):
            client = TestClient(app)

            self.assertEqual(client.get("/health").status_code, 503)
            self.assertEqual(client.get("/api/health").status_code, 503)

    def test_root_and_client_routes_serve_compiled_react_shell(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies FastAPI serves the compiled React shell from /.
        """

        with TemporaryDirectory() as static_dir:
            index_file = Path(static_dir) / "index.html"
            index_file.write_text(
                '<!doctype html><div id="root"></div>',
                encoding="utf-8",
            )

            with patch.object(
                main_module.get_settings(),
                "static_dir",
                Path(static_dir),
            ):
                client = TestClient(app)
                root_response = client.get("/")
                route_response = client.get("/active")

        self.assertEqual(root_response.status_code, 200)
        self.assertIn("root", root_response.text)
        self.assertEqual(route_response.status_code, 200)
        self.assertIn("root", route_response.text)

    def test_missing_react_build_reports_unready(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies the shell route reports unready without a build.
        """

        with TemporaryDirectory() as static_dir, patch.object(
            main_module.get_settings(),
            "static_dir",
            Path(static_dir),
        ):
            client = TestClient(app)
            response = client.get("/")

        self.assertEqual(response.status_code, 503)

    def test_api_routes_are_not_served_by_react_fallback(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies API paths are preserved ahead of the React fallback.
        """

        client = TestClient(app)

        self.assertEqual(client.get("/api/not-found").status_code, 404)


class DatabaseConfigurationTests(TestCase):
    """Database configuration coverage for the scaffold."""

    def test_local_preview_uses_sqlite_without_database_url(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies local preview can boot without external credentials.
        """

        settings = Settings(_env_file=None, DATABASE_URL=None, APP_ENV="local")

        database_url = resolve_database_url(settings)

        self.assertTrue(database_url.startswith("sqlite:///"))

    def test_render_environment_requires_database_url(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies deployed boot paths require configured PostgreSQL.
        """

        settings = Settings(
            _env_file=None,
            DATABASE_URL=None,
            APP_ENV="production",
        )

        with self.assertRaises(RuntimeError):
            resolve_database_url(settings)

    def test_render_environment_rejects_sqlite(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies deployed boot paths do not fall back to SQLite.
        """

        settings = Settings(
            _env_file=None,
            DATABASE_URL="sqlite:///preview.sqlite3",
            APP_ENV="production",
        )

        with self.assertRaises(RuntimeError):
            resolve_database_url(settings)

    def test_render_postgres_url_gets_tls_mode(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies deployed PostgreSQL connections request TLS.
        """

        settings = Settings(
            _env_file=None,
            DATABASE_URL="postgresql+psycopg://user:pass@db.example/app",
            APP_ENV="production",
        )

        self.assertIn("sslmode=require", resolve_database_url(settings))

    def test_configured_tls_mode_is_preserved(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies strict configured TLS modes are not weakened.
        """

        database_url = (
            "postgresql+psycopg://user:pass@db.example/app"
            "?sslmode=verify-full"
        )
        settings = Settings(
            _env_file=None,
            DATABASE_URL=database_url,
            APP_ENV="production",
        )

        self.assertEqual(resolve_database_url(settings), database_url)

    def test_unsupported_database_scheme_fails_configuration(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies unsupported database schemes fail before boot.
        """

        settings = Settings(
            _env_file=None,
            DATABASE_URL="mysql://user:pass@db.example/app",
            APP_ENV="local",
        )

        with self.assertRaises(RuntimeError):
            resolve_database_url(settings)

    def test_readiness_returns_false_for_sqlalchemy_errors(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies database connectivity failures become unready status.
        """

        with patch(
            "api.db.get_engine",
            side_effect=SQLAlchemyError("offline"),
        ):
            self.assertFalse(check_database_ready())

    def test_readiness_allows_unexpected_errors_to_surface(self) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-001
        AC-001 verifies programming/configuration errors are not masked.
        """

        with patch(
            "api.db.get_engine",
            side_effect=RuntimeError("bad config"),
        ), self.assertRaises(RuntimeError):
            check_database_ready()
