"""Tests for TASK-002 session handling."""

from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from api.accounts import (
    account_table,
    create_auth_schema,
    provision_account,
    reset_account_password,
    session_table,
)
from api.audit import audit_table
from api.auth import GENERIC_SIGN_IN_ERROR, sign_in_throttle
from api.main import app


def _credential(*parts: str) -> str:
    return " ".join(parts)


def _memory_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )


class SessionRouteTests(TestCase):
    """Session route and reset contract coverage."""

    def setUp(self) -> None:
        self.engine = _memory_engine()
        create_auth_schema(self.engine)
        sign_in_throttle.reset()
        self.engine_patch = patch("api.auth.get_engine", return_value=self.engine)
        self.accounts_engine_patch = patch(
            "api.accounts.get_engine",
            return_value=self.engine,
        )
        self.engine_patch.start()
        self.accounts_engine_patch.start()
        self.client = TestClient(app, base_url="https://testserver")

    def tearDown(self) -> None:
        self.engine_patch.stop()
        self.accounts_engine_patch.stop()
        sign_in_throttle.reset()

    def test_provisioned_account_can_sign_in_and_invalid_password_is_generic(
        self,
    ) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-002
        AC-002 verifies provisioned credentials succeed and invalid ones use
        the generic safe error.
        """

        valid_credential = _credential("correct", "horse", "battery", "staple")
        invalid_credential = _credential("not", "the", "current", "value")
        provision_account(
            email="Owner@Example.com",
            password=valid_credential,
            engine=self.engine,
        )

        invalid_response = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": invalid_credential,
            },
        )
        valid_response = self.client.post(
            "/api/session",
            json={
                "email": "OWNER@example.com",
                "password": valid_credential,
            },
        )
        check_response = self.client.get("/api/session")

        self.assertEqual(invalid_response.status_code, 401)
        self.assertEqual(
            invalid_response.json(),
            {"detail": GENERIC_SIGN_IN_ERROR},
        )
        self.assertEqual(valid_response.status_code, 204)
        self.assertIn("todo_session", valid_response.cookies)
        self.assertIn("HttpOnly", valid_response.headers["set-cookie"])
        self.assertIn("Secure", valid_response.headers["set-cookie"])
        self.assertIn("SameSite=lax", valid_response.headers["set-cookie"])
        self.assertEqual(valid_response.headers["cache-control"], "no-store")
        self.assertEqual(check_response.status_code, 204)

    def test_administrator_reset_keeps_account_id_and_allows_new_password(
        self,
    ) -> None:
        """
        run_id=8880a5ad1fd4497a8ffadc2d539ba940 task_id=TASK-002
        AC-003 verifies administrator reset keeps account identity and lets
        the new password sign in.
        """

        original_credential = _credential("original", "sign-in", "value")
        replacement_credential = _credential("replacement", "sign-in", "value")
        account = provision_account(
            email="owner@example.com",
            password=original_credential,
            engine=self.engine,
        )
        old_sign_in = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": original_credential,
            },
        )
        self.assertEqual(old_sign_in.status_code, 204)

        reset_account = reset_account_password(
            new_password=replacement_credential,
            account_id=account.id,
            engine=self.engine,
        )
        old_check = self.client.get("/api/session")
        old_password_response = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": original_credential,
            },
        )
        new_password_response = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": replacement_credential,
            },
        )

        with self.engine.connect() as connection:
            account_rows = connection.execute(select(account_table)).all()
            revoked_sessions = connection.execute(
                select(session_table).where(
                    session_table.c.revoked_at.is_not(None),
                ),
            ).all()

        self.assertEqual(reset_account.id, account.id)
        self.assertEqual(len(account_rows), 1)
        self.assertEqual(account_rows[0]._mapping["id"], account.id)
        self.assertGreaterEqual(len(revoked_sessions), 1)
        self.assertEqual(old_check.status_code, 401)
        self.assertEqual(old_password_response.status_code, 401)
        self.assertEqual(new_password_response.status_code, 204)

    def test_session_events_are_audited_without_raw_email(self) -> None:
        """TASK-002 verifies sign-in outcomes are written to restricted audit."""

        valid_credential = _credential("audit", "sign-in", "value")
        invalid_credential = _credential("audit", "rejected", "value")
        provision_account(
            email="Owner@Example.com",
            password=valid_credential,
            engine=self.engine,
        )

        self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": invalid_credential,
            },
        )
        self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": valid_credential,
            },
        )

        with self.engine.connect() as connection:
            audit_rows = connection.execute(
                select(audit_table).order_by(audit_table.c.id),
            ).all()

        events = [row._mapping for row in audit_rows]
        self.assertEqual(
            [event["event_type"] for event in events],
            ["account_provisioned", "sign_in", "sign_in"],
        )
        self.assertEqual(events[1]["outcome"], "failure")
        self.assertEqual(events[1]["reason"], "invalid_credentials")
        self.assertEqual(events[2]["outcome"], "success")
        self.assertNotIn(
            "owner@example.com",
            {str(value) for event in events for value in event.values()},
        )

    def test_state_changing_session_routes_reject_untrusted_origin(
        self,
    ) -> None:
        """TASK-002 verifies browser mutations reject untrusted origins."""

        valid_credential = _credential("origin", "guard", "value")
        provision_account(
            email="owner@example.com",
            password=valid_credential,
            engine=self.engine,
        )

        response = self.client.post(
            "/api/session",
            headers={"Origin": "https://attacker.example"},
            json={
                "email": "owner@example.com",
                "password": valid_credential,
            },
        )

        self.assertEqual(response.status_code, 403)

    def test_repeated_failed_sign_in_attempts_are_throttled(self) -> None:
        """TASK-002 verifies repeated failed sign-ins receive 429."""

        valid_credential = _credential("throttle", "valid", "value")
        invalid_credential = _credential("throttle", "invalid", "value")
        provision_account(
            email="owner@example.com",
            password=valid_credential,
            engine=self.engine,
        )

        responses = [
            self.client.post(
                "/api/session",
                json={
                    "email": "owner@example.com",
                    "password": invalid_credential,
                },
            )
            for _ in range(sign_in_throttle.max_failures + 1)
        ]

        self.assertEqual([item.status_code for item in responses[:-1]], [401] * 5)
        self.assertEqual(responses[-1].status_code, 429)

    def test_delete_session_revokes_cookie_session(self) -> None:
        """TASK-002 verifies sign-out revokes server-side session state."""

        valid_credential = _credential("delete", "session", "value")
        provision_account(
            email="owner@example.com",
            password=valid_credential,
            engine=self.engine,
        )
        sign_in = self.client.post(
            "/api/session",
            json={
                "email": "owner@example.com",
                "password": valid_credential,
            },
        )
        self.assertEqual(sign_in.status_code, 204)

        delete_response = self.client.delete("/api/session")
        check_response = self.client.get("/api/session")

        with self.engine.connect() as connection:
            revoked_sessions = connection.execute(
                select(session_table).where(
                    session_table.c.revoked_at.is_not(None),
                ),
            ).all()

        self.assertEqual(delete_response.status_code, 204)
        self.assertGreaterEqual(len(revoked_sessions), 1)
        self.assertEqual(check_response.status_code, 401)
