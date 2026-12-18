"""Shared credential helpers for account provisioning and sign-in."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os

PBKDF2_ITERATIONS = 310_000
SALT_BYTES = 16


def normalize_email(email: str) -> str:
    """Normalize email for stable account lookup."""

    return email.strip().lower()


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256."""

    password_salt = salt or os.urandom(SALT_BYTES)
    password_bytes = password.encode("utf-8")
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        password_salt,
        PBKDF2_ITERATIONS,
    )
    salt_text = base64.urlsafe_b64encode(password_salt).decode("ascii")
    digest_text = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_text}${digest_text}"


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash."""

    try:
        algorithm, iterations, salt_text, digest_text = password_hash.split("$")
    except ValueError:
        return False

    if algorithm != "pbkdf2_sha256":
        return False

    salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
    expected_digest = base64.urlsafe_b64decode(digest_text.encode("ascii"))
    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        int(iterations),
    )
    return hmac.compare_digest(actual_digest, expected_digest)
