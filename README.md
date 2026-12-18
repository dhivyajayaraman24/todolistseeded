# todolisttrackerseeded

Same-origin React and FastAPI scaffold for the Simple To-Do List application.
FastAPI serves API readiness routes and the compiled React shell from one web
origin, matching the Render deployment topology.

## Project Layout

- `frontend/` contains the React/Vite app.
- `backend/` contains the FastAPI app, database configuration, and migrations.
- `buildiq.preview.json` declares the BuildIQ preview processes.

## Local Setup

Install frontend dependencies:

```sh
cd frontend
npm install
```

Install backend dependencies:

```sh
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

For local preview, omit `DATABASE_URL` and the backend will use
`backend/local_preview.sqlite3`. Set `DATABASE_URL` when testing PostgreSQL.

## Initial Login Seed

Local preview can provision the first login account without embedding
credentials in frontend code:

```sh
cd backend
SEED_INITIAL_LOGIN=true \
SEED_ADMIN_EMAIL=preview@example.com \
SEED_ADMIN_PASSWORD='change-me-locally' \
SEED_ADMIN_ROLE=administrator \
python -m api.seed_demo_access
```

The command creates the sole account only when none exists. Normal reruns leave
the existing account and password unchanged. Set
`SEED_ADMIN_FORCE_RESET=true` only when an administrator password reset is
intended; this uses the reset operation and revokes existing sessions.

When `DATABASE_URL` is absent, the seed uses the local SQLite preview database.
When `DATABASE_URL` is configured, it seeds that database and does not fall back
to SQLite on connection or permission failures.

The preview credentials API is available at
`/api/preview/login-credentials` only for isolated local preview runs with
`SHOW_LOGIN_CREDENTIALS=true` and the seed credential environment variables set.
It returns `404` in production, Render-style deployed environments, or when the
display flag/configuration is absent. Do not enable credential display for
Render acceptance or production unless the environment is explicitly isolated
for preview.

## Development

Run the API:

```sh
cd backend
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Run the React dev server:

```sh
cd frontend
npm run dev
```

Vite proxies same-origin `/api` requests to the local FastAPI server.

## Build And Same-Origin Start

Build the React shell:

```sh
cd frontend
npm run build
```

Start FastAPI after the build:

```sh
cd backend
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

Readiness is available at `/health` and `/api/health`. The compiled React shell
is served at `/`.

## Migrations

Migrations are wired through Alembic:

```sh
cd backend
alembic upgrade head
alembic revision -m "describe change"
```

Future feature tasks should add reversible migration revisions under
`backend/migrations`.

## Render Deployment Layout

Deploy one Render web service per environment from this repository. The service
build should install backend dependencies, install frontend dependencies, run
`npm run build` in `frontend`, and start `uvicorn api.main:app` from `backend`.

Production and acceptance Render environments must set `DATABASE_URL` to their
environment-specific managed PostgreSQL database. Render runtimes, and any
`APP_ENV` of `production`, `acceptance`, `staging`, or `render`, require
PostgreSQL and add `sslmode=require` when the URL does not already specify an
equivalent TLS mode. If PostgreSQL is configured but unavailable, startup and
readiness do not fall back to SQLite.

See `docs/deployment-and-recovery.md` for the administrator release evidence:
isolated acceptance and production services, database TLS and encryption checks,
backup and restore targets, session revocation after restore, monitoring
notification drills, safe logging rules, browser restart verification, and the
required BuildIQ evidence boundaries.
