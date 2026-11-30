# Tests

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start summary -->
22 tests · Passed 10 · Failed 0 · Skipped 0 · Not run 12

Acceptance criteria covered: 7/40 · passing: 0/40
<!-- sdlc:auto:end summary -->

<!-- sdlc:auto:start tests -->
## Sprint 1

### US-001: Sign in with email and password

| Criteria | Test | Level | Result | File |
|---|---|---|---|---|
| — | test_access_token_round_trips_the_subject | Unit | Passed | `backend/tests/test_security.py` |
| — | test_password_hash_round_trips | Unit | Passed | `backend/tests/test_security.py` |
| — | test_tampered_token_is_rejected | Unit | Passed | `backend/tests/test_security.py` |
| AC-001 | [AC-001] sign in as employee lands on the dashboard | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |
| AC-001 | [AC-001] sign in as hr_admin lands on the employee directory | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |
| AC-002 | [AC-002] a bad password shows one non-field error and stays on /login | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |
| AC-015 | [AC-015] an authenticated employee sees their own profile and manager | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |
| — | [AC-guard] visiting a protected route while signed out redirects to /login | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |
| — | [NFR-008] the login screen is usable on a mobile viewport | E2E | Not run yet | `frontend/e2e/auth.spec.ts` |

### US-002: Role-based access enforcement

| Criteria | Test | Level | Result | File |
|---|---|---|---|---|
| AC-004 | [AC-004] an employee who visits /employees directly is redirected with an access-denied message | E2E | Not run yet | `frontend/e2e/rbac.spec.ts` |
| AC-004 | [AC-004] signed in as an employee, no HR Admin navigation is shown | E2E | Not run yet | `frontend/e2e/rbac.spec.ts` |

### US-003: Create and edit employee profiles

| Criteria | Test | Level | Result | File |
|---|---|---|---|---|
| AC-007 | [AC-007] HR Admin creates an employee through the form and sees them in the directory | E2E | Not run yet | `frontend/e2e/employees.spec.ts` |
| AC-008 | [AC-008] HR Admin edits an employee's field, saves, and sees the new value after a reload | E2E | Not run yet | `frontend/e2e/employees.spec.ts` |
| AC-009 | [AC-009] the create form offers no field beyond name, email, role and manager | E2E | Not run yet | `frontend/e2e/employees.spec.ts` |

## Project setup

| Criteria | Test | Level | Result | File |
|---|---|---|---|---|
| — | test_health_reports_ok | Unit | Passed | `backend/tests/test_health.py` |
| — | test_the_openapi_document_builds | Unit | Passed | `backend/tests/test_health.py` |
| — | test_employee_hierarchy_round_trips | Unit | Passed | `backend/tests/test_models.py` |
| — | test_goal_owns_its_key_results | Unit | Passed | `backend/tests/test_models.py` |
| — | test_a_stub_route_returns_a_typed_placeholder | Unit | Passed | `backend/tests/test_routes.py` |
| — | test_every_spec_endpoint_is_registered | Unit | Passed | `backend/tests/test_routes.py` |
| — | test_feedback_request_body_rejects_empty_content | Unit | Passed | `backend/tests/test_routes.py` |
| — | the app loads | E2E | Not run yet | `frontend/e2e/example.spec.ts` |
<!-- sdlc:auto:end tests -->
