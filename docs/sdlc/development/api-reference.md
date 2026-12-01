# API Reference

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start endpoints -->
| Method | Path | Handler | Source | Summary |
|---|---|---|---|---|
| GET | /admin/employees | list_employees | `backend/app/routers/employees.py:39` | — |
| POST | /admin/employees | create_employee | `backend/app/routers/employees.py:59` | — |
| PATCH | /admin/employees/{id} | update_employee | `backend/app/routers/employees.py:105` | — |
| POST | /admin/imports | create_import | `backend/app/routers/admin.py:26` | — |
| GET | /admin/imports/{job_id} | get_import_job | `backend/app/routers/admin.py:57` | — |
| POST | /auth/login | login | `backend/app/routers/auth.py:19` | — |
| GET | /dashboard | get_dashboard | `backend/app/routers/dashboard.py:13` | — |
| GET | /employees/{id}/goals | get_employee_goals | `backend/app/routers/employees.py:147` | — |
| GET | /feedback | list_feedback | `backend/app/routers/feedback.py:80` | — |
| POST | /feedback | write_feedback | `backend/app/routers/feedback.py:36` | — |
| POST | /feedback/requests | request_feedback | `backend/app/routers/feedback.py:60` | — |
| POST | /goals | create_goal | `backend/app/routers/goals.py:43` | — |
| PATCH | /goals/{goal_id}/key-results/{key_result_id} | update_key_result | `backend/app/routers/goals.py:57` | — |
| POST | /goals/{goal_id}/review | review_goal | `backend/app/routers/goals.py:92` | — |
| POST | /goals/{goal_id}/submit | submit_goal | `backend/app/routers/goals.py:75` | — |
| GET | /health | health | `backend/app/main.py:45` | Liveness probe, and the only route here that is not a stub. |
| GET | /me | get_me | `backend/app/routers/me.py:14` | — |
| GET | /notifications | list_notifications | `backend/app/routers/notifications.py:12` | — |
| POST | /notifications/{notification_id}/read | mark_notification_read | `backend/app/routers/notifications.py:17` | — |
<!-- sdlc:auto:end endpoints -->

<!-- sdlc:auto:start drift -->
**Designed but missing:**

- PATCH /goals/{id}/key-results/{kr_id}
- POST /admin/employees/{id}/erase
- POST /goals/{id}/review
- POST /goals/{id}/submit
- POST /me/consent
- POST /me/data-export
- POST /notifications/{id}/read

**Code only:**

- GET /admin/employees
- PATCH /goals/{goal_id}/key-results/{key_result_id}
- POST /goals/{goal_id}/review
- POST /goals/{goal_id}/submit
- POST /notifications/{notification_id}/read
<!-- sdlc:auto:end drift -->

<!-- sdlc:auto:start source -->
Generated from commit `f8e27fd`
<!-- sdlc:auto:end source -->
