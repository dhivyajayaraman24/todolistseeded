"""Same-origin FastAPI entrypoint for API and React build hosting."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.auth import router as auth_router
from api.db import DEPLOYED_ENVIRONMENTS, check_database_ready, get_settings
from api.preview_config import get_preview_credential_settings
from api.tasks import router as tasks_router

NO_STORE_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}

app = FastAPI(
    title="Simple To-Do List",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(auth_router)
app.include_router(tasks_router)


def _static_dir() -> Path:
    return get_settings().static_dir


def _index_file() -> Path:
    return _static_dir() / "index.html"


@app.get("/health", include_in_schema=False)
def health() -> Response:
    """Public readiness endpoint for service and database connectivity."""

    if not check_database_ready():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    return Response(status_code=status.HTTP_200_OK)


@app.get("/api/health", include_in_schema=False)
def api_health() -> Response:
    """BuildIQ readiness alias for the public health endpoint."""

    return health()


def _preview_credentials_payload() -> dict[str, str] | None:
    settings = get_settings()
    is_deployed = (
        settings.runtime_environment in DEPLOYED_ENVIRONMENTS
        or settings.is_render_environment
    )
    if is_deployed:
        return None

    return get_preview_credential_settings().payload()


@app.get("/api/preview/login-credentials", include_in_schema=False)
def preview_login_credentials(response: Response) -> dict[str, str]:
    """Return isolated local preview credentials when explicitly enabled."""

    response.headers.update(NO_STORE_HEADERS)
    payload = _preview_credentials_payload()
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            headers=NO_STORE_HEADERS,
        )

    return payload


if (_static_dir() / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=_static_dir() / "assets"),
        name="assets",
    )


@app.get("/", include_in_schema=False)
def serve_root() -> FileResponse:
    """Serve the compiled React shell from FastAPI."""

    if not _index_file().is_file():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE)

    return FileResponse(_index_file())


@app.get("/{path:path}", include_in_schema=False)
def serve_react_route(path: str) -> FileResponse:
    """Serve client routes while preserving reserved API paths."""

    if path.startswith("api/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    return serve_root()
