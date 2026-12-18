"""Session routes and authentication dependencies."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, insert, select, update
from sqlalchemy.engine import Connection

from api.accounts import Account, account_table, session_table
from api.audit import record_audit_event
from api.credentials import normalize_email, verify_password
from api.db import get_engine, get_settings

SESSION_COOKIE_NAME = "todo_session"
SESSION_TTL = timedelta(hours=12)
GENERIC_SIGN_IN_ERROR = "Invalid email or password."
NO_STORE_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}

router = APIRouter(prefix="/api", tags=["session"])


class SessionCredentials(BaseModel):
    """Credentials accepted by the sign-in endpoint."""

    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


@dataclass
class SignInThrottle:
    """Small in-process throttle for repeated failed sign-ins."""

    max_failures: int = 5
    window: timedelta = timedelta(minutes=15)
    lockout: timedelta = timedelta(minutes=15)

    def __post_init__(self) -> None:
        self._failures: dict[str, list[datetime]] = {}
        self._locked_until: dict[str, datetime] = {}

    def is_limited(self, key: str) -> bool:
        """Return whether the key is temporarily throttled."""

        now = datetime.now(UTC)
        locked_until = self._locked_until.get(key)
        if locked_until is not None and locked_until > now:
            return True
        if locked_until is not None:
            self._locked_until.pop(key, None)

        self._failures[key] = self._recent_failures(key, now)
        return False

    def record_failure(self, key: str) -> None:
        """Record a failed sign-in and lock the key when needed."""

        now = datetime.now(UTC)
        failures = self._recent_failures(key, now)
        failures.append(now)
        self._failures[key] = failures
        if len(failures) >= self.max_failures:
            self._locked_until[key] = now + self.lockout

    def record_success(self, key: str) -> None:
        """Clear failure state after a successful sign-in."""

        self._failures.pop(key, None)
        self._locked_until.pop(key, None)

    def reset(self) -> None:
        """Clear all throttle state for deterministic tests."""

        self._failures.clear()
        self._locked_until.clear()

    def _recent_failures(self, key: str, now: datetime) -> list[datetime]:
        cutoff = now - self.window
        return [
            failed_at
            for failed_at in self._failures.get(key, [])
            if failed_at >= cutoff
        ]


sign_in_throttle = SignInThrottle()


def session_token_digest(token: str) -> str:
    """Return the server-stored verifier for an opaque session token."""

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def no_store(response: Response) -> None:
    """Mark authentication responses as non-cacheable."""

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def set_session_cookie(response: Response, token: str) -> None:
    """Attach a nonpersistent secure session cookie."""

    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        secure=True,
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Clear the browser session cookie."""

    response.delete_cookie(
        SESSION_COOKIE_NAME,
        secure=True,
        httponly=True,
        samesite="lax",
        path="/",
    )


def trusted_origin(request: Request) -> None:
    """Reject browser state-changing requests from untrusted origins."""

    if request.method in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        return

    origin = request.headers.get("origin")
    if origin is None:
        return

    parsed_origin = urlparse(origin)
    request_origin = f"{request.url.scheme}://{request.url.netloc}"
    trusted = {
        item.strip().rstrip("/")
        for item in get_settings().trusted_origins.split(",")
        if item.strip()
    }
    trusted.add(request_origin)

    if f"{parsed_origin.scheme}://{parsed_origin.netloc}" not in trusted:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)


def _throttle_key(request: Request, normalized_email: str) -> str:
    client_host = request.client.host if request.client else "unknown"
    return f"{client_host}:{normalized_email}"


def _auth_failed() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=GENERIC_SIGN_IN_ERROR,
        headers=NO_STORE_HEADERS,
    )


def _session_unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        headers=NO_STORE_HEADERS,
    )


def _throttled() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers=NO_STORE_HEADERS,
    )


def _cleanup_expired_sessions(connection: Connection) -> None:
    connection.execute(
        delete(session_table).where(
            session_table.c.expires_at <= datetime.now(UTC),
        ),
    )


def current_account(
    request: Request,
) -> object:
    """Return the authenticated account for reusable route dependencies."""

    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise _session_unauthorized()

    with get_engine().begin() as connection:
        _cleanup_expired_sessions(connection)
        row = connection.execute(
            select(account_table)
            .join(
                session_table,
                session_table.c.account_id == account_table.c.id,
            )
            .where(
                and_(
                    session_table.c.verifier_digest
                    == session_token_digest(token),
                    session_table.c.revoked_at.is_(None),
                    session_table.c.expires_at > datetime.now(UTC),
                ),
            ),
        ).first()

    if row is None:
        raise _session_unauthorized()

    mapping = row._mapping
    return Account(
        id=mapping["id"],
        email=mapping["email"],
        normalized_email=mapping["normalized_email"],
        role=mapping["role"],
        password_hash=mapping["password_hash"],
    )


CurrentAccount = Annotated[object, Depends(current_account)]
TrustedOrigin = Annotated[None, Depends(trusted_origin)]


@router.post(
    "/session",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(trusted_origin)],
)
def create_session(
    credentials: SessionCredentials,
    request: Request,
    response: Response,
) -> Response:
    """Create a server-side session for the provisioned account."""

    normalized = normalize_email(credentials.email)
    throttle_key = _throttle_key(request, normalized)
    if sign_in_throttle.is_limited(throttle_key):
        raise _throttled()

    failed_sign_in = False
    token: str | None = None
    with get_engine().begin() as connection:
        _cleanup_expired_sessions(connection)
        row = connection.execute(
            select(account_table).where(
                account_table.c.normalized_email == normalized,
            ),
        ).first()
        is_valid = row is not None and verify_password(
            credentials.password,
            row._mapping["password_hash"],
        )

        if not is_valid:
            record_audit_event(
                connection,
                event_type="sign_in",
                outcome="failure",
                actor="browser",
                normalized_email=normalized,
                reason="invalid_credentials",
            )
            failed_sign_in = True
        else:
            token = secrets.token_urlsafe(48)
            account_id = row._mapping["id"]
            connection.execute(
                insert(session_table).values(
                    verifier_digest=session_token_digest(token),
                    account_id=account_id,
                    created_at=datetime.now(UTC),
                    expires_at=datetime.now(UTC) + SESSION_TTL,
                    revoked_at=None,
                ),
            )
            record_audit_event(
                connection,
                event_type="sign_in",
                outcome="success",
                actor="browser",
                account_id=account_id,
                normalized_email=normalized,
            )

    if failed_sign_in:
        sign_in_throttle.record_failure(throttle_key)
        no_store(response)
        raise _auth_failed()

    sign_in_throttle.record_success(throttle_key)
    if token is None:
        msg = "Session token was not created."
        raise RuntimeError(msg)
    set_session_cookie(response, token)
    no_store(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/session", status_code=status.HTTP_204_NO_CONTENT)
def check_session(
    response: Response,
    account: CurrentAccount,
) -> Response:
    """Confirm whether the browser has an active session."""

    _ = account
    no_store(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.delete(
    "/session",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(trusted_origin)],
)
def delete_session(request: Request, response: Response) -> Response:
    """Revoke the current browser session."""

    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        with get_engine().begin() as connection:
            connection.execute(
                update(session_table)
                .where(
                    session_table.c.verifier_digest
                    == session_token_digest(token),
                )
                .values(revoked_at=datetime.now(UTC)),
            )
    clear_session_cookie(response)
    no_store(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
