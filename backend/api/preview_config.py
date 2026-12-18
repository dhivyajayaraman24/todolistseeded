"""Preview-only credential display configuration."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class PreviewCredentialSettings(BaseSettings):
    """Settings for the local preview credentials endpoint."""

    show_login_credentials: bool = Field(
        default=False,
        alias="SHOW_LOGIN_CREDENTIALS",
    )
    seed_admin_email: str = Field(default="", alias="SEED_ADMIN_EMAIL")
    seed_admin_password: str | None = Field(
        default=None,
        alias="SEED_ADMIN_PASSWORD",
    )
    seed_admin_role: str = Field(default="", alias="SEED_ADMIN_ROLE")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def payload(self) -> dict[str, str] | None:
        """Return the display payload when explicitly configured."""

        email = self.seed_admin_email.strip()
        role = self.seed_admin_role.strip()
        if (
            not self.show_login_credentials
            or not email
            or not role
            or self.seed_admin_password is None
        ):
            return None

        return {
            "email": email,
            "role": role,
            "password": self.seed_admin_password,
        }


@lru_cache
def get_preview_credential_settings() -> PreviewCredentialSettings:
    """Return cached preview credential display settings."""

    return PreviewCredentialSettings()
