# Developer Guide

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start status -->
_Up to date._
<!-- sdlc:auto:end status -->

<!-- sdlc:auto:start source -->
Generated from commit `f8e27fd` · model `claude-sonnet-5`
<!-- sdlc:auto:end source -->

<!-- sdlc:auto:start overview -->
PMS 2 performance is a generated performance-management system consisting of two separate apps in one repo. The frontend (frontend/) is an approved Vite + React 19 + TypeScript SPA with Tailwind styling; its screens (Dashboard, Goals, Feedback, My Profile, Employee directory, Login) were reviewed as a design and currently run against seeded sample data, talking to the backend through a single apiFetch wrapper in src/lib/api.ts. The backend (backend/) is a FastAPI 0.115 service backed by SQLAlchemy 2.0 models, with Alembic migration files tracking schema changes and a SQLite database by default (switchable to Postgres via DATABASE_URL). Some routes (auth/login, /me, goal creation/update/submit, feedback write/request, admin employee CRUD, CSV import) are implemented with real persistence and RBAC; the rest are typed stubs returning a StubResponse placeholder, reflecting that only part of the approved API spec has been built so far. Bulk employee CSV imports are processed asynchronously by a worker (app/worker.py, backend/Dockerfile.worker) via a Redis-backed queue (app/queue.py).
<!-- sdlc:auto:end overview -->

<!-- sdlc:auto:start prerequisites -->
- Python 3.12 (matches backend/Dockerfile base image)
- pip
- Node.js (recent LTS; frontend uses Vite 6, React 19, TypeScript 5.6)
- npm
- Docker and Docker Compose (optional, for Postgres 16 and Redis via docker-compose.yml)
<!-- sdlc:auto:end prerequisites -->

<!-- sdlc:auto:start setup -->
1. Clone the repository.
2. Copy .env.example to .env at the repo root and set values for your environment (see ENVIRONMENT.md for what each one controls).
3. (Optional) Run `docker-compose up -d` from the repo root to start local Postgres (db) and Redis (redis-queue, redis) containers if you don't want to use the SQLite default.
4. Backend: `cd backend && pip install -r requirements.txt`
5. Frontend: `cd frontend && npm install`
<!-- sdlc:auto:end setup -->

<!-- sdlc:auto:start run -->
| Name | Command | Description |
|---|---|---|
| backend dev server | `cd backend && uvicorn app.main:app --reload` | Runs the FastAPI app with auto-reload; serves on http://localhost:8000, using SQLite at ./app.db unless DATABASE_URL is set. |
| frontend dev server | `cd frontend && npm run dev` | Starts the Vite dev server for the SPA (default http://localhost:5173), which is in the backend's default CORS allow-list. |
| frontend build | `cd frontend && npm run build` | Bundles the SPA with Vite; does not typecheck. |
| frontend preview | `cd frontend && npm run preview` | Serves the production build locally for manual or e2e verification. |
| local infra | `docker-compose up -d` | Starts Postgres (db), and two Redis instances (redis-queue, redis) for local development. |
<!-- sdlc:auto:end run -->

<!-- sdlc:auto:start structure -->
| Path | Purpose |
|---|---|
| `.devcontainer` | Dev container configuration for a consistent local/editor environment. |
| `.quorq` | Platform metadata written by the Quorq SDLC tooling (handoff, prepared, project-start state); not application code. |
| `backend` | FastAPI service: app code, Alembic migrations, tests and scripts. |
| `backend/app` | Application package: main.py entrypoint, config, database/session setup, models, schemas, routers, security/auth, caching, queue, worker, storage and seed data. |
| `backend/alembic` | Alembic migration environment and versioned schema migrations (versions/0001 through 0008). |
| `backend/tests` | Pytest suite: unit and integration tests for routers, RBAC, security and models. |
| `backend/scripts` | Operational scripts, e.g. check_connections.py for verifying DB/queue connectivity. |
| `frontend` | React SPA: screens, shared UI/auth libraries, tests, and Playwright e2e specs. |
| `frontend/src` | Application source: App.tsx route table/shell, screens/ (one module per approved screen), lib/ (api client, auth, ui components, icons, brand tokens). |
| `frontend/e2e` | Playwright acceptance test specs (auth, employees, rbac, example). |
| `frontend/coverage` | Vitest coverage output (json-summary) read by the platform's dashboard. |
<!-- sdlc:auto:end structure -->

<!-- sdlc:auto:start conventions -->
- One FastAPI router per resource area (auth, me, admin, employees, goals, feedback, dashboard, notifications), each mounted in app/main.py.
- Pydantic schemas (app/schemas.py) are kept separate from SQLAlchemy models (app/models.py); response schemas use ConfigDict(from_attributes=True) to build directly from ORM rows.
- Mutation request schemas use ConfigDict(extra='forbid') so unexpected/unminimised fields are rejected rather than silently accepted.
- Unimplemented endpoints return a typed StubResponse (status: 'not_implemented') instead of raising, so the OpenAPI document stays complete while handlers are built incrementally.
- Primary keys are string UUIDs generated with uuid.uuid4 as the SQLAlchemy column default.
- Authorization is enforced via FastAPI dependencies in app/deps.py (e.g. require_hr_admin, require_self_or_report) rather than in-handler checks.
- Schema changes are expressed as Alembic migrations under backend/alembic/versions rather than ad hoc DDL.
- Frontend screens live one-per-module under src/screens with a colocated *.test.tsx; route guards (RequireAuth, RequireRole) wrap the route table in App.tsx.
- All frontend API calls go through the single apiFetch helper in src/lib/api.ts, which attaches the bearer token and centralises 401/403 handling.
<!-- sdlc:auto:end conventions -->

<!-- sdlc:auto:start testing -->
| Name | Command | Description |
|---|---|---|
| backend tests | `cd backend && pytest` | Runs the unit and integration suite under backend/tests. |
| backend lint | `cd backend && ruff check .` | Lints the backend Python code. |
| backend format check | `cd backend && ruff format .` | Formats/checks formatting of backend Python code. |
| frontend unit tests | `cd frontend && npm test` | Runs Vitest component tests colocated with the screens. |
| frontend lint | `cd frontend && npm run lint` | Runs ESLint over the frontend app (the gate the platform runs during development). |
| frontend typecheck | `cd frontend && npm run typecheck` | Runs tsc --noEmit; not run by npm run build, so worth checking separately. |
| frontend e2e install | `cd frontend && npm run test:e2e:install` | Installs the Chromium browser Playwright needs, before the first e2e run. |
| frontend e2e tests | `cd frontend && npm run test:e2e` | Runs Playwright specs in frontend/e2e; without E2E_BASE_URL it boots the backend from backend/.venv and the built frontend preview itself. |
<!-- sdlc:auto:end testing -->

<!-- sdlc:auto:start troubleshooting -->
| Problem | Solution |
|---|---|
| Frontend calls to the API fail with a CORS error in the browser console. | Set ALLOWED_ORIGINS (comma-separated) to include the frontend's origin; the backend otherwise only allows http://localhost:5173 and http://127.0.0.1:5173 by default. |
| Every API request returns 401 Unauthorized. | Log in via POST /auth/login to obtain a token (the frontend stores it under localStorage key pms_auth_token); ensure an Employee row with matching email/password exists in the database. |
| `npm run test:e2e` fails to start the backend. | Playwright's webServer expects a Python virtualenv at backend/.venv with dependencies already installed (`.venv/bin/python -m uvicorn app.main:app`); create and populate that venv, or set E2E_BASE_URL to point at an already-running deployment instead. |
| CSV import job stays 'queued' and never completes. | The import is processed by a separate worker (backend/app/worker.py, built from backend/Dockerfile.worker) consuming the Redis queue (app/queue.py); make sure a Redis instance and the worker process are running, e.g. via docker-compose up -d. |
| `npm run build` succeeds but deployment fails on type errors. | Run `npm run typecheck` (tsc --noEmit); the build step does not typecheck, so type errors in generated screens can slip through build but not a stricter CI/typecheck gate. |
<!-- sdlc:auto:end troubleshooting -->
