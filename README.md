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
