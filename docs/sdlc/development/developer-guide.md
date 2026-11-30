# Developer Guide

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start status -->
_Up to date._
<!-- sdlc:auto:end status -->

<!-- sdlc:auto:start source -->
Generated from commit `2b09999` · model `claude-sonnet-5`
<!-- sdlc:auto:end source -->

<!-- sdlc:auto:start overview -->
PMS 2 performance is a generated performance-management system consisting of two separate apps in one repo: a Vite + React 19 single-page frontend built from an approved design (currently running on seeded sample data), and a FastAPI backend that implements a handful of real endpoints (login, employee directory, goal creation, feedback, consent, erasure) while the rest of its approved API surface is scaffolded as typed stub responses. The backend uses SQLAlchemy models with Alembic migrations and defaults to a local SQLite file so it runs without any database server; Postgres and Redis are available via docker-compose for a closer-to-production setup.
<!-- sdlc:auto:end overview -->

<!-- sdlc:auto:start prerequisites -->
- Node.js (for Vite 6 / React 19 / TypeScript 5.6 tooling in frontend/package.json)
- npm
- Python 3.12 (as used in backend/Dockerfile)
- pip
- Docker and Docker Compose (optional, for Postgres/Redis via docker-compose.yml)
<!-- sdlc:auto:end prerequisites -->

<!-- sdlc:auto:start setup -->
1. Clone the repository
2. Copy .env.example to .env and fill in any values it defines
3. cd backend && pip install -r requirements.txt
4. cd frontend && npm install
5. (Optional) docker compose up -d to start Postgres and Redis containers defined in docker-compose.yml, then set DATABASE_URL to point at the Postgres container instead of the SQLite default
6. (Optional, for e2e tests) cd frontend && npm run test:e2e:install to fetch the Playwright Chromium browser
<!-- sdlc:auto:end setup -->

<!-- sdlc:auto:start run -->
| Name | Command | Description |
|---|---|---|
| backend dev | `cd backend && uvicorn app.main:app --reload` | Runs the FastAPI service locally with auto-reload; serves on port 8000 and uses the local SQLite DB (app.db) unless DATABASE_URL is set. |
| frontend dev | `cd frontend && npm run dev` | Starts the Vite dev server for the React SPA (default http://localhost:5173). |
| frontend build | `cd frontend && npm run build` | Bundles the frontend for deployment with vite build; does not typecheck. |
| frontend preview | `cd frontend && npm run preview` | Serves the production build locally for verification. |
<!-- sdlc:auto:end run -->

<!-- sdlc:auto:start structure -->
| Path | Purpose |
|---|---|
| `.devcontainer` | VS Code devcontainer configuration for a consistent development environment |
| `.quorq` | Metadata from the Quorq AI SDLC platform (handoff/project-start state); not application code |
| `backend` | FastAPI service: app code, Alembic migrations, scripts, Dockerfiles, and tests |
| `backend/app` | Application source: routers, models, schemas, database/config, security, services, worker, and seed logic |
| `backend/alembic` | Alembic migration environment and versioned schema migrations |
| `backend/tests` | Unit and integration tests (pytest), split into tests/unit and tests/integration plus top-level test modules |
| `backend/scripts` | Operational helper scripts (e.g. check_connections.py) |
| `frontend` | Vite + React SPA: approved screens, shared UI/icon/brand libraries, and build tooling |
| `frontend/src` | App source: screens/ (one module per approved screen), App.tsx (routing/shell), lib/ (api client, auth, ui, icons, brand) |
| `frontend/e2e` | Playwright acceptance test specs run against the built app or a deployed URL |
<!-- sdlc:auto:end structure -->

<!-- sdlc:auto:start conventions -->
- Backend: one router module per API component (auth, me, admin, employees, goals, feedback, dashboard, notifications) under app/routers/, registered in app/main.py
- Unimplemented backend endpoints return a typed StubResponse (schemas.py) instead of raising, keeping the OpenAPI document complete for endpoints not yet built
- Pydantic request schemas use model_config = ConfigDict(extra="forbid") to enforce minimal, approved data fields (e.g. EmployeeCreate/Update, GoalCreate, FeedbackCreate)
- SQLAlchemy models (app/models.py) use UUID string primary keys and are the single source of truth migrated only via Alembic under backend/alembic/versions
- Backend request-scoped DB access goes through the get_db dependency in app/database.py; auth/role checks go through dependencies in app/deps.py and app/security.py
- Frontend screens live one-per-file under src/screens/, each with a co-located *.test.tsx component test
- Frontend shares a component/icon vocabulary (src/lib/ui.tsx, src/lib/icons.tsx) and brand tokens (src/lib/brand.ts, src/index.css) across screens
- Frontend API access goes through the single apiFetch helper in src/lib/api.ts, which attaches the bearer token and centralizes 401/403 handling
- Client-side route protection in App.tsx (RequireAuth, RequireRole) mirrors but does not replace backend authorization
<!-- sdlc:auto:end conventions -->

<!-- sdlc:auto:start testing -->
| Name | Command | Description |
|---|---|---|
| backend tests | `cd backend && pytest` | Runs the pytest suite (unit and integration tests under backend/tests). |
| backend lint | `cd backend && ruff check .` | Lints the backend Python code with Ruff. |
| backend format | `cd backend && ruff format .` | Formats backend Python code with Ruff. |
| frontend unit tests | `cd frontend && npm test` | Runs Vitest component tests under src/ using jsdom. |
| frontend lint | `cd frontend && npm run lint` | Runs ESLint over the frontend app; used as a development gate. |
| frontend typecheck | `cd frontend && npm run typecheck` | Runs tsc --noEmit; not run by the build step, so worth running separately. |
| frontend e2e | `cd frontend && npm run test:e2e` | Runs Playwright acceptance specs in frontend/e2e; builds/serves the app locally (and starts the backend via uvicorn) unless E2E_BASE_URL is set. |
<!-- sdlc:auto:end testing -->

<!-- sdlc:auto:start troubleshooting -->
| Problem | Solution |
|---|---|
| `npm run test:e2e` fails because no browser is installed | Run `npm run test:e2e:install` once to fetch the Playwright Chromium browser before running the e2e suite. |
| `npm run build` succeeds but the app has type errors | Run `npm run typecheck` (tsc --noEmit) separately, since the build step does not typecheck. |
| Backend `pytest` fails with `ModuleNotFoundError: No module named 'app'` | Run pytest from the backend/ directory; backend/pytest.ini sets pythonpath=. relative to that directory. |
| Frontend requests to the backend are blocked by CORS | Set ALLOWED_ORIGINS (comma-separated) to the frontend's origin for the backend; it otherwise only allows http://localhost:5173 and http://127.0.0.1:5173. |
| Backend uses an unexpected SQLite file instead of Postgres | Set the DATABASE_URL environment variable to the Postgres connection string (e.g. from docker-compose's db service); without it, app/database.py defaults to sqlite:///./app.db. |
<!-- sdlc:auto:end troubleshooting -->
