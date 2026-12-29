# Developer Guide

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start status -->
_Up to date._
<!-- sdlc:auto:end status -->

<!-- sdlc:auto:start source -->
Generated from commit `97e07b5` · model `claude-sonnet-5`
<!-- sdlc:auto:end source -->

<!-- sdlc:auto:start overview -->
PMS 2 performance is a generated performance-management system split into two independent apps in one repo. The frontend (`frontend/`) is an approved React 19 + Vite SPA with screens (Dashboard, Goals, Feedback, Employees, My Profile, Login) that currently run on seeded sample data and talk to the backend through a single `apiFetch` client. The backend (`backend/`) is a FastAPI 0.115 service backed by SQLAlchemy models and Alembic migrations, defaulting to a local SQLite file so it runs with no database server, but pointable at Postgres via `DATABASE_URL`. A handful of endpoints (auth, me, goals, feedback, employee directory, CSV import) are implemented; the rest are typed stubs returning `StubResponse` until built. Background work (CSV import processing) goes through an Arq/Redis queue and a separate worker process.
<!-- sdlc:auto:end overview -->

<!-- sdlc:auto:start prerequisites -->
- Node.js (for Vite 6 / React 19, per frontend/package.json)
- npm
- Python 3.12 (per backend/Dockerfile)
- pip
- Docker and Docker Compose (optional, for Postgres and Redis via docker-compose.yml)
<!-- sdlc:auto:end prerequisites -->

<!-- sdlc:auto:start setup -->
1. Clone the repository
2. Copy .env.example to .env and fill in any required values
3. cd backend && pip install -r requirements.txt
4. (optional) docker compose up -d db redis-queue redis -- starts Postgres and Redis if you don't want the SQLite/no-queue defaults
5. cd frontend && npm install
<!-- sdlc:auto:end setup -->

<!-- sdlc:auto:start run -->
| Name | Command | Description |
|---|---|---|
| backend dev | `cd backend && uvicorn app.main:app --reload` | Runs the FastAPI service locally with auto-reload; defaults to a local SQLite file (app.db) unless DATABASE_URL is set. |
| frontend dev | `cd frontend && npm run dev` | Starts the Vite dev server for the React SPA. |
| frontend build | `cd frontend && npm run build` | Bundles the app with Vite (does not typecheck). |
| frontend preview | `cd frontend && npm run preview` | Serves the production build locally. |
| infra up | `docker compose up -d` | Starts Postgres (db) and two Redis instances (redis-queue, redis) defined in docker-compose.yml. |
<!-- sdlc:auto:end run -->

<!-- sdlc:auto:start structure -->
| Path | Purpose |
|---|---|
| `.devcontainer` | VS Code/Codespaces devcontainer configuration |
| `.quorq` | Quorq AI SDLC platform metadata (handoff/prepared/project-start state), not application code |
| `backend` | FastAPI service: app code, migrations, tests, scripts, Dockerfiles |
| `backend/app` | Application package: main.py entrypoint, routers, models, schemas, database/config, security, services, queue, worker |
| `backend/alembic` | Alembic migration environment and versioned schema migrations |
| `backend/tests` | Pytest unit and integration tests |
| `backend/scripts` | Operational scripts (e.g. check_connections.py) |
| `frontend` | Vite + React 19 single-page app |
| `frontend/src` | App source: screens (one per approved screen), lib (api client, auth, ui, icons, brand tokens), App.tsx route shell, main.tsx entrypoint |
| `frontend/e2e` | Playwright end-to-end specs |
<!-- sdlc:auto:end structure -->

<!-- sdlc:auto:start conventions -->
- Backend: one APIRouter module per resource group under backend/app/routers (auth, me, admin, employees, goals, feedback, dashboard, notifications), mounted in app/main.py
- Backend: Pydantic schema pairs per entity in app/schemas.py (e.g. *Create, *Update, *Out, *Response), with extra="forbid" on mutating request bodies
- Backend: SQLAlchemy models (app/models.py) use string UUID primary keys and created_at/updated_at timestamps; schema changes flow only through Alembic migrations, never ad hoc
- Backend: request-scoped DB sessions via Depends(get_db); auth/role checks via Depends(get_current_employee), Depends(require_hr_admin), Depends(require_self_or_report(...))
- Backend: reusable typed errors in app/errors.py exposing openapi_response() and raise_as_http(), referenced in router `responses=` and raised in handlers
- Backend: unimplemented routes return a typed StubResponse rather than failing, so the OpenAPI document stays complete during incremental development
- Frontend: one module per approved screen under src/screens, each with a colocated *.test.tsx
- Frontend: shared component/icon vocabulary in src/lib/ui.tsx and src/lib/icons.tsx; brand tokens in src/lib/brand.ts and index.css
- Frontend: all backend calls go through the single apiFetch wrapper in src/lib/api.ts, which attaches a bearer token and centralises 401/403 handling
- Frontend: route guarding (auth required, role required) implemented as wrapper components in App.tsx using react-router-dom's Outlet
<!-- sdlc:auto:end conventions -->

<!-- sdlc:auto:start testing -->
| Name | Command | Description |
|---|---|---|
| backend tests | `cd backend && pytest` | Runs unit and integration tests (pytest.ini sets pythonpath=. and testpaths=tests). |
| backend lint | `cd backend && ruff check .` | Lints the backend with Ruff. |
| backend format check | `cd backend && ruff format .` | Formats backend code with Ruff. |
| frontend unit tests | `cd frontend && npm test` | Runs Vitest component tests colocated with screens/components. |
| frontend lint | `cd frontend && npm run lint` | Runs ESLint over the frontend; this is the gate the platform runs during development. |
| frontend typecheck | `cd frontend && npm run typecheck` | Runs tsc --noEmit; not run by npm run build. |
| frontend format check | `cd frontend && npm run format:check` | Checks formatting with Prettier. |
| frontend e2e | `cd frontend && npm run test:e2e` | Runs Playwright specs from e2e/; without E2E_BASE_URL it builds/serves the frontend and boots the backend (via backend/.venv) itself. |
| install e2e browsers | `cd frontend && npm run test:e2e:install` | Installs the Chromium browser Playwright needs. |
<!-- sdlc:auto:end testing -->

<!-- sdlc:auto:start troubleshooting -->
| Problem | Solution |
|---|---|
| Backend fails to import app modules when running pytest from a different directory | Run pytest from backend/ (pytest.ini sets pythonpath=. and testpaths=tests relative to that directory). |
| Frontend calls to the API fail with CORS errors | Set the backend's ALLOWED_ORIGINS env var to a comma-separated list including the frontend's origin; without it, only http://localhost:5173 and http://127.0.0.1:5173 are allowed (see app/main.py). |
| npm run build succeeds but deployment/typecheck fails | Run npm run typecheck (tsc --noEmit) separately -- vite build does not typecheck and generated screens can pass the build while failing tsc. |
| CSV import jobs created via POST /admin/imports never complete | Ensure a Redis instance is reachable (docker compose up -d redis-queue) and a worker process consuming app.worker.process_csv_import is running, since import processing is queued, not inline. |
| Backend data disappears or behaves oddly across restarts | By default the backend uses a local SQLite file (sqlite:///./app.db) created by app/database.py; set DATABASE_URL to the Postgres instance from docker-compose.yml (service db) for persistent/multi-process use. |
| Playwright e2e run can't start the backend | The webServer config expects a backend/.venv with dependencies installed; create it with python -m venv .venv inside backend and install backend/requirements.txt there before running npm run test:e2e. |
<!-- sdlc:auto:end troubleshooting -->
