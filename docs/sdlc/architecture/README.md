# Architecture

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start narrative -->
## Overview

### ARCH-SUMMARY · approved · source: architecture:summary

Lightweight performance management system for a single multi-region org (up to a few thousand employees), built on React 19, FastAPI 0.115, PostgreSQL 16 and AWS, with Redis-backed background processing and S3 object storage.

Backend exposes REST APIs for email/password auth with JWT, RBAC across Employee/Manager/HR Admin, employee profiles and reporting hierarchy, CSV bulk import, OKR-style goals with key results and manager approval, continuous feedback and feedback requests, personal dashboards, in-app notifications, and GDPR-level data access/export/erasure/consent. A Redis-backed arq worker runs background work (CSV import, scheduled reminders, notification fan-out); Redis also caches dashboard aggregates and sessions. S3 holds uploaded CSVs and generated exports in the chosen EU region, with encryption at rest/in transit and access audit logging to meet GDPR-level standards.

**Related:** REQ-TECH-STACK, REQ-SERVICES, REQ-SCOPE

### ARCH-COMP-WEB · approved · source: architecture:component:web

Web SPA (React 19): responsive, role-aware UI for sign-in, dynamic goal/feedback forms, personal dashboards with charts, employee directory, CSV upload, notifications and GDPR data export requests.

Component 'web' -- Responsive, role-aware UI for sign-in, dynamic goal/feedback forms, personal dashboards with charts, employee directory, CSV upload, notifications and GDPR data export requests.

**Related:** REQ-FEAT-SIGNIN, REQ-FEAT-GOALS, REQ-FEAT-DASHBOARD, REQ-FEAT-DIRECTORY, REQ-FEAT-FEEDBACK, REQ-FEAT-NOTIFICATIONS, REQ-FEAT-DATAPROTECTION

### ARCH-COMP-API · approved · source: architecture:component:api

Backend API (FastAPI 0.115): REST API for auth, RBAC enforcement, profiles/hierarchy, goals/key results and approval, feedback, notifications, dashboards and GDPR access/export/erasure/consent; validates and minimises input, writes audit logs, enqueues background jobs.

Endpoints: POST /auth/login (JWT, generic error on failure); GET /me; POST /admin/employees; PATCH /admin/employees/{id}; POST /admin/imports; GET /admin/imports/{job_id}; POST /goals; PATCH /goals/{id}/key-results/{kr_id}; POST /goals/{id}/submit; GET /employees/{id}/goals; POST /goals/{id}/review; GET /dashboard (served from cache); POST /feedback; POST /feedback/requests; GET /feedback; GET /notifications; POST /notifications/{id}/read; POST /me/data-export; POST /admin/employees/{id}/erase; POST /me/consent.

**Related:** REQ-FEAT-SIGNIN, REQ-FEAT-DIRECTORY, REQ-FEAT-GOALS, REQ-FEAT-FEEDBACK, REQ-FEAT-NOTIFICATIONS, REQ-FEAT-DASHBOARD, REQ-FEAT-DATAPROTECTION, NFR-001, NFR-002, NFR-003, NFR-006

### ARCH-COMP-WORKER · approved · source: architecture:component:worker

Background Worker (FastAPI 0.115, Python arq worker): processes queued/scheduled jobs for CSV import, reminders/notification fan-out, and GDPR export/erasure processing.

Processes queued and scheduled jobs: CSV bulk import/update with per-row validation, deadline/feedback-request reminders and in-app notification fan-out, and GDPR export/erasure processing.

**Related:** REQ-FEAT-DIRECTORY, REQ-FEAT-NOTIFICATIONS, REQ-FEAT-DATAPROTECTION, NFR-006

### ARCH-COMP-DB · approved · source: architecture:component:db

Relational Database (PostgreSQL 16): stores employees, hierarchy, goals, key results, feedback, feedback requests, notifications, consents and audit logs with referential integrity and transactional correctness; encrypted at rest, hosted in EU region.

Entities: employees (id, name, email, password_hash, role, manager_id, status, is_anonymised, created_at, updated_at); goals (id, employee_id, title, description, status, progress, approval_status, created_at); key_results (id, goal_id, title, target_value, current_value, status); feedback (id, author_id, recipient_id, request_id, content, created_at); feedback_requests (id, requester_id, target_id, status, created_at); notifications (id, user_id, type, message, is_read, created_at); consents (id, employee_id, purpose, status, recorded_at); csv_import_jobs (id, uploaded_by, s3_key, status, summary, created_at); audit_logs (id, actor_id, action, entity, entity_id, details, created_at).

**Related:** NFR-004, NFR-007

### ARCH-COMP-REDIS · approved · source: architecture:component:redis

Cache & Job Queue (Redis 7): caches org-wide/dashboard aggregate results and user sessions, and backs the background job queue for batch and scheduled work.

Caches org-wide/dashboard aggregate results and user sessions, and backs the background job queue for batch and scheduled work. Deployed as redis:7-alpine container.

**Related:** NFR-005, NFR-006

### ARCH-COMP-S3 · approved · source: architecture:component:s3

Object Storage (Amazon S3): durably stores uploaded CSV import files and generated CSV data exports in the chosen GDPR region, separate from the database, with server-side encryption.

Durably stores uploaded CSV import files and generated CSV data exports in the chosen GDPR (EU) region, separate from the database, with server-side encryption.

**Related:** REQ-SERVICES, NFR-004

### ARCH-CP-SIGNIN · approved · source: architecture:critical-path:sign-in-rbac

Sign-in and RBAC enforcement: user signs in, receives a JWT, and every subsequent request is authorised against role and manager-report relationship.

User signs in with email and password, receives a JWT, and every subsequent request is authorised against the user's role and the manager-report relationship. Failed sign-in returns a single non-revealing error.

**Related:** REQ-FEAT-SIGNIN, NFR-001, NFR-002

### ARCH-CP-CSV · approved · source: architecture:critical-path:csv-import

CSV bulk import of employees: HR Admin uploads to S3, a background job validates and applies rows, reporting a processed summary without corrupting valid records.

HR Admin uploads a CSV to S3, a background job validates each row, creates/updates employees and reporting relationships, rejects only failing rows and records a processed summary without corrupting valid records.

**Related:** REQ-FEAT-DIRECTORY, NFR-006, NFR-009

### ARCH-CP-GOALAPPROVAL · approved · source: architecture:critical-path:goal-approval

Goal creation and manager approval: employee creates an objective with key results, updates progress, submits for approval; manager approves/requests changes and employee is notified.

Employee creates an objective with key results, updates progress which recalculates overall goal progress, submits for approval; the manager (only for direct reports) approves or requests changes and the employee sees the outcome plus a notification.

**Related:** REQ-FEAT-GOALS

### ARCH-CP-GDPR · approved · source: architecture:critical-path:gdpr

GDPR data export and erasure: employee requests export of profile/goals/feedback; HR Admin actions approved erasure; all access/erasure actions audit-logged.

An employee requests an export of their profile, goals and feedback; an HR Admin actions an approved erasure which removes or anonymises personal data per retention policy. All access and erasure actions are audit-logged.

**Related:** REQ-FEAT-DATAPROTECTION, NFR-004

### ARCH-TECH-FRONTEND · approved · source: architecture:technology-decision:frontend

React 19 chosen over Vue and Angular to render the form-heavy, role-aware interface as a responsive SPA.

Renders the form-heavy, role-aware interface here -- dynamic goal/key-result forms, feedback forms, three role dashboards with charts and CSV upload -- as a responsive SPA usable on desktop and mobile browsers. Alternatives considered: Vue, Angular.

**Related:** REQ-TECH-STACK

### ARCH-TECH-BACKEND · approved · source: architecture:technology-decision:backend

FastAPI 0.115 chosen over Django REST Framework and Flask to host business logic with Pydantic-enforced validation.

Hosts the business logic over structured data -- RBAC, goal approval flow, CSV import, GDPR export/erasure -- with Pydantic request validation enforcing data minimisation and strict input handling. Alternatives considered: Django REST Framework, Flask.

**Related:** REQ-TECH-STACK

### ARCH-TECH-DATABASE · approved · source: architecture:technology-decision:database

PostgreSQL 16 chosen over MySQL and SQL Server for relational integrity, aggregation queries and GDPR auditability.

Enforces the highly relational model (employees, hierarchy, goals, key results, feedback) transactionally, runs dashboard aggregation queries, and supports row-level controls and auditability for GDPR access/erasure. Alternatives considered: MySQL, SQL Server.

**Related:** REQ-TECH-STACK

### ARCH-TECH-CLOUD · approved · source: architecture:technology-decision:cloud

AWS chosen over Azure and GCP to keep data in a chosen EU region with managed RDS, S3 and VPC networking.

Keeps all data in a chosen EU region with managed RDS PostgreSQL, S3 and VPC networking to lock down an internal tool and deliver the GDPR residency and deletion story. Alternatives considered: Azure, GCP.

**Related:** REQ-TECH-STACK

### ARCH-DEPLOY-TOPOLOGY · approved · source: architecture:deployment-nodes

Planned deployment topology: static web hosting via S3+CloudFront, API and worker on ECS Fargate, RDS PostgreSQL, Redis, and an EU S3 bucket with SSE.

- Web static hosting: S3 + CloudFront, React 19 build.
- API service: ECS Fargate, FastAPI 0.115 (Python/uvicorn).
- Worker service: ECS Fargate, FastAPI 0.115 (Python arq worker).
- Database: RDS PostgreSQL 16.
- Cache & queue: Redis, redis:7-alpine container.
- Object storage: Amazon S3 bucket (EU region, SSE enabled).

**Related:** ARCH-COMP-WEB, ARCH-COMP-API, ARCH-COMP-WORKER, ARCH-COMP-DB, ARCH-COMP-REDIS, ARCH-COMP-S3
<!-- sdlc:auto:end narrative -->

<!-- sdlc:auto:start building-blocks -->
## Building Block View

| ID | Name | Technology | Responsibility | Depends on |
|---|---|---|---|---|
| web | Web SPA | React 19 | Responsive, role-aware UI for sign-in, dynamic goal/feedback forms, personal dashboards with charts, employee directory, CSV upload, notifications and GDPR data export requests. | api |
| api | Backend API | FastAPI 0.115 | REST API for authentication, RBAC enforcement, profiles and hierarchy, goals/key results and approval, feedback, notifications, dashboards and GDPR access/export/erasure/consent. Validates and minimises input, writes audit logs, enqueues background jobs. | db, redis, s3, worker |
| worker | Background Worker | FastAPI 0.115 (Python arq worker) | Processes queued and scheduled jobs: CSV bulk import/update with per-row validation, deadline/feedback-request reminders and in-app notification fan-out, and GDPR export/erasure processing. | db, redis, s3 |
| db | Relational Database | PostgreSQL 16 | Stores employees, reporting hierarchy, goals, key results, feedback, feedback requests, notifications, consents and audit logs with referential integrity and transactional correctness. Encrypted at rest, hosted in the EU region for GDPR residency. | — |
| redis | Cache & Job Queue | Redis 7 | Caches org-wide/dashboard aggregate results and user sessions, and backs the background job queue for batch and scheduled work. | — |
| s3 | Object Storage | Amazon S3 | Durably stores uploaded CSV import files and generated CSV data exports in the chosen GDPR region, separate from the database, with server-side encryption. | — |

```mermaid
graph TD
  c_web["Web SPA"]
  c_api["Backend API"]
  c_worker["Background Worker"]
  c_db["Relational Database"]
  c_redis["Cache & Job Queue"]
  c_s3["Object Storage"]
  c_web --> c_api
  c_api --> c_db
  c_api --> c_redis
  c_api --> c_s3
  c_api --> c_worker
  c_worker --> c_db
  c_worker --> c_redis
  c_worker --> c_s3
```
<!-- sdlc:auto:end building-blocks -->

<!-- sdlc:auto:start runtime -->
## Runtime View

### Sign-in and RBAC enforcement

User signs in with email and password, receives a JWT, and every subsequent request is authorised against the user's role and the manager-report relationship. Failed sign-in returns a single non-revealing error.

- **Components:** web, api, db, redis
- **Modules:** auth.router, auth.security, rbac.dependencies, audit.service
- **Key functions:** login(email, password), verify_password(raw, hash), create_access_token(user), require_role(role), assert_can_view_employee(actor, target_id)

```mermaid
sequenceDiagram
  participant U as Web
  participant A as API
  participant D as DB
  participant R as Redis
  U->>A: POST /auth/login email+password
  A->>D: fetch employee by email
  A->>A: verify password hash
  alt invalid
    A-->>U: 401 generic error
  else valid
    A->>R: store session
    A-->>U: 200 JWT + role landing
  end
  U->>A: GET /employees/42/goals with JWT
  A->>A: require_role and assert_can_view_employee
  A->>D: load if authorised
  A-->>U: 200 data or 403 denied
```

### CSV bulk import of employees

HR Admin uploads a CSV to S3, a background job validates each row, creates/updates employees and reporting relationships, rejects only failing rows and records a processed summary without corrupting valid records.

- **Components:** web, api, s3, redis, worker, db
- **Modules:** imports.router, imports.service, worker.csv_import, employees.repository
- **Key functions:** upload_csv(file), enqueue_import(job_id, s3_key), process_csv(job_id), validate_row(row), upsert_employee(row), write_import_summary(job_id, results)

```mermaid
sequenceDiagram
  participant U as Web
  participant A as API
  participant S as S3
  participant R as Redis
  participant W as Worker
  participant D as DB
  U->>A: POST /imports CSV file
  A->>S: put object
  A->>R: enqueue import job
  A-->>U: 202 job accepted
  W->>R: dequeue job
  W->>S: get CSV object
  W->>W: validate rows, collect failures
  W->>D: upsert valid rows in transaction
  W->>D: save summary and failed-row report
  U->>A: GET /imports/id
  A->>D: read summary
  A-->>U: 200 processed and failed rows
```

### Goal creation and manager approval

Employee creates an objective with key results, updates progress which recalculates overall goal progress, submits for approval; the manager (only for direct reports) approves or requests changes and the employee sees the outcome plus a notification.

- **Components:** web, api, db, redis, worker
- **Modules:** goals.router, goals.service, goals.progress, rbac.dependencies, notifications.service
- **Key functions:** create_goal(employee_id, payload), update_key_result(kr_id, value, status), recalculate_goal_progress(goal_id), submit_for_approval(goal_id), review_goal(goal_id, decision, manager_id), notify(user_id, event)

```mermaid
sequenceDiagram
  participant U as Web
  participant A as API
  participant D as DB
  participant R as Redis
  participant W as Worker
  U->>A: POST /goals title+key_results
  A->>A: validate title and >=1 key result
  A->>D: insert goal and key results
  A-->>U: 201 goal
  U->>A: POST /goals/id/submit
  A->>D: set approval_status pending
  A->>R: enqueue notify manager
  W->>D: insert notification
  U->>A: POST /goals/id/review approve
  A->>A: assert manager of owner
  A->>D: update approval_status
  A->>R: enqueue notify employee
  A-->>U: 200 outcome
```

### GDPR data export and erasure

An employee requests an export of their profile, goals and feedback; an HR Admin actions an approved erasure which removes or anonymises personal data per retention policy. All access and erasure actions are audit-logged.

- **Components:** web, api, worker, s3, db, redis
- **Modules:** gdpr.router, gdpr.export_service, gdpr.erasure_service, audit.service
- **Key functions:** request_export(employee_id), build_export_bundle(employee_id), action_erasure(employee_id), anonymise_employee(employee_id), record_audit(actor, action, entity_id)

```mermaid
sequenceDiagram
  participant U as Web
  participant A as API
  participant R as Redis
  participant W as Worker
  participant D as DB
  participant S as S3
  U->>A: POST /me/data-export
  A->>R: enqueue export job
  A->>D: record_audit export requested
  W->>D: gather profile goals feedback
  W->>S: write export file
  W->>D: save export ready
  U->>A: GET /me/data-export download
  A-->>U: 200 export file link
  U->>A: POST /admin/employees/id/erase
  A->>A: require HR Admin
  A->>D: anonymise or delete personal data
  A->>D: record_audit erasure actioned
  A-->>U: 200 erased
```
<!-- sdlc:auto:end runtime -->

<!-- sdlc:auto:start deployment-view -->
## Deployment View

| Name | Service | Runtime | Scaling | Environment |
|---|---|---|---|---|
| Web static hosting | S3 + CloudFront | React 19 build | CDN edge | dev |
| API service | ECS Fargate | FastAPI 0.115 (Python/uvicorn) | horizontal, 1-3 tasks | dev |
| Worker service | ECS Fargate | FastAPI 0.115 (Python arq worker) | horizontal, 1-2 tasks | dev |
| Database | RDS PostgreSQL 16 | PostgreSQL 16 | single instance (EU region, encrypted at rest) | dev |
| Cache & queue | Redis | redis:7-alpine container | single instance | dev |
| Object storage | Amazon S3 | S3 bucket (EU region, SSE enabled) | managed | dev |

| Source | Target | Protocol |
|---|---|---|
| Web static hosting | API service | HTTPS |
| API service | Database | TLS/PostgreSQL |
| API service | Cache & queue | TCP/Redis |
| API service | Object storage | HTTPS |
| Worker service | Database | TLS/PostgreSQL |
| Worker service | Cache & queue | TCP/Redis |
| Worker service | Object storage | HTTPS |

```mermaid
graph LR
  n_Web_static_hosting["Web static hosting<br/>S3 + CloudFront"]
  n_API_service["API service<br/>ECS Fargate"]
  n_Worker_service["Worker service<br/>ECS Fargate"]
  n_Database["Database<br/>RDS PostgreSQL 16"]
  n_Cache___queue["Cache & queue<br/>Redis"]
  n_Object_storage["Object storage<br/>Amazon S3"]
  n_Web_static_hosting -->|"HTTPS"| n_API_service
  n_API_service -->|"TLS/PostgreSQL"| n_Database
  n_API_service -->|"TCP/Redis"| n_Cache___queue
  n_API_service -->|"HTTPS"| n_Object_storage
  n_Worker_service -->|"TLS/PostgreSQL"| n_Database
  n_Worker_service -->|"TCP/Redis"| n_Cache___queue
  n_Worker_service -->|"HTTPS"| n_Object_storage
```
<!-- sdlc:auto:end deployment-view -->

<!-- sdlc:auto:start decisions -->
## Architecture Decisions

| Layer | Choice | ADR |
|---|---|---|
| Frontend | React 19 | [ADR-0001](adr/frontend.md) |
| Backend | FastAPI 0.115 | [ADR-0002](adr/backend.md) |
| Database | PostgreSQL 16 | [ADR-0003](adr/database.md) |
| Cloud | AWS | [ADR-0004](adr/cloud.md) |
<!-- sdlc:auto:end decisions -->

<!-- sdlc:auto:start links -->
## Related Documents

- [Data Model](data-model.md)
- [API Specification](api/openapi.yaml)
- [Architecture Decision Records](adr/README.md)
<!-- sdlc:auto:end links -->
