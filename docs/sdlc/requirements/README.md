# Product Requirements

> Maintained by QuorQ AI SDLC. Text between `sdlc:auto` markers is regenerated; anything outside them is yours and is kept.

<!-- sdlc:auto:start narrative -->
## Summary

### REQ-STACK · approved · source: requirements:stack

Product owner approved an exact technology stack: FastAPI backend, AWS cloud, PostgreSQL database, React frontend. Teams must design against these exactly, with no substitutions.

- Backend: FastAPI 0.115 -- fits the business logic (cycle phases, approval flows, RBAC, HRIS sync, CSV import, scheduled notifications); Python base simplifies reporting/aggregation and CSV/PDF generation; request validation supports GDPR-level data minimisation and strict input handling.
- Cloud: AWS -- supports data residency (e.g. EU) and deletion story for a multi-region, GDPR-governed workforce; provides managed PostgreSQL (RDS), file storage (S3), and networking to lock down an internal tool; broad support eases hosting/handover.
- Database: PostgreSQL 16 -- enforces relational integrity and transactions for employees, hierarchy, goals, cycles, assessments, feedback and ratings; handles hierarchy and rating-distribution queries; row-level controls and auditability support GDPR access/erasure; runs comfortably at a few thousand employees without tuning.
- Frontend: React 19 -- suited to form-heavy, interactive UI (goal trees, configurable review forms/rating scales, 360 rater selection, three role-specific dashboards with charts/exports); renders dynamic, admin-configurable forms; widely known, easing staffing/maintenance.

### REQ-SERVICES · approved · source: requirements:services

Three runtime services approved: S3 for file storage, Redis as a background job queue, and Redis as a cache. Required API keys/env vars are specified.

- File storage: Amazon S3 (saas) -- env: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, S3_BUCKET. Stores uploaded CSV imports and generated CSV/PDF report/review exports durably, cheaply, in the chosen GDPR region, separate from the database.
- Queue: Redis (as a queue), container redis:7-alpine -- Backs background processing for bulk CSV import/update, HRIS sync, scheduled deadline reminders and bulk notification email sending so these do not block user requests.
- Cache: Redis, container redis:7-alpine -- Caches expensive org-wide completion and rating-distribution dashboard results, and user sessions, to keep HR reporting responsive at a few thousand employees.
API keys/env vars required by the app: AWS_ACCESS_KEY_ID, AWS_REGION, AWS_SECRET_ACCESS_KEY, REDIS_URL, S3_BUCKET.

### REQ-SCOPE · approved · source: requirements:scope

Delivery scope is lightweight (requirements v1). In-scope capabilities centre on goal tracking, a personal dashboard, continuous feedback and employee profiles. Several previously suggested integrations are explicitly out of scope.

In scope: Goal and objective setting and tracking (OKR-style); Personal dashboard of own goals and progress; Writing and viewing continuous feedback; Employee profile records.
Out of scope -- do not design or build: Native mobile apps (iOS/Android); Email (SendGrid was removed from the stack); SSO (WorkOS was removed from the stack); HRIS (BambooHR was removed from the stack).

### REQ-FEAT-SIGNIN · approved · source: requirements:functional:Sign-in & access

Covers authentication and role-based access gating across the application for Employee, Manager and HR Admin roles.

- Sign in with email and password: Registered users log in with email and password and are routed to the landing page matching their role; incorrect credentials are refused.
- Role-based access enforcement: System governs visibility and actions by role -- Managers see their own data and direct reports' data, HR Admins manage profiles and reporting hierarchy, Employees cannot reach administrative functions.

### REQ-FEAT-DIRECTORY · approved · source: requirements:functional:Employee directory

Covers HR Admin management of employee profiles and reporting hierarchy, bulk CSV import, and an employee's view of their own profile.

- Create and edit employee profiles: HR Admins create profiles with required fields (name, email, role) and edit existing ones; saved changes reflect everywhere the profile is shown.
- Maintain reporting hierarchy: HR Admins assign each employee a manager and define reporting structure; changing a manager assignment updates direct reports of both the previous and new manager.
- Bulk import employees via CSV: HR Admins upload a CSV to create/update employees and reporting relationships; system shows a processing summary, rejects invalid/incomplete rows, and reports which rows failed and why without corrupting valid records.
- View own employee profile: An employee can open their own profile to confirm details and see their assigned manager.

### REQ-FEAT-GOALS · approved · source: requirements:functional:Goals & objectives

Covers OKR-style goal creation, progress tracking, and manager review/approval of direct reports' goals.

- Create goals and objectives: Employees create objectives with title, description and one or more measurable key results; saved and listed among their goals; saving is prevented if title or any key result is missing.
- Track and update goal progress: Employees update a key result's progress value or status; the goal's overall progress recalculates and saves; marking a goal complete or closed changes its status.
- Manager review and approval of goals: Managers view objectives, key results and progress of direct reports, and approve or request changes to goals submitted for approval; approval outcome is visible to the employee; access to non-reports' goals is denied.

### REQ-FEAT-DASHBOARD · approved · source: requirements:functional:My dashboard

Covers the personal dashboard summarising a user's goals and progress.

- Personal goals and progress dashboard: Each user sees a dashboard summarising their active goals with progress and status, which updates as goals change; when there are no goals yet, an empty state prompts the user to create one.

### REQ-FEAT-FEEDBACK · approved · source: requirements:functional:Continuous feedback

Covers writing feedback for a colleague, requesting feedback, and viewing feedback given/received with access restrictions.

- Write feedback for a colleague: Any logged-in user selects a colleague and writes feedback text at any time, which is saved and associated with that colleague; submitting empty feedback is prevented.
- Request feedback: A user requests feedback from a chosen colleague, recorded so the colleague can see and respond; the requester can then view the response.
- View feedback given and received: An employee views feedback addressed to them and feedback they have written for others; attempts to view feedback addressed to others the user is not entitled to see are denied.

### REQ-FEAT-NOTIFICATIONS · approved · source: requirements:functional:Notifications

Covers in-app notifications for relevant events.

- Receive in-app notifications: Logged-in users receive in-app notifications for relevant events such as feedback requests and goal updates; viewing a notification marks it as read.

### REQ-FEAT-DATAPROTECTION · approved · source: requirements:functional:Data protection

Covers employee data access/export, HR Admin-actioned erasure requests, and consent recording with data minimisation.

- Access and export own personal data: An employee requests a copy of the personal data the system holds about them and receives their profile, goals and feedback data in an exportable format.
- Handle data erasure requests: HR Admins action an approved employee data erasure request, removing or anonymising the person's personal data in line with the retention policy; after erasure, that employee's personal data is no longer accessible in the application.
- Record consent and minimise data: When records are created or imported, only fields necessary for performance management are stored; where consent is required for a processing purpose, the relevant consent status is recorded and can be retrieved.

### NFR-001 · approved · source: requirements:nonfunctional:NFR-001

[security] Sign-in failures must not reveal whether the email or password was wrong.

When a sign-in attempt fails, the system denies access and shows a single error that does not reveal whether the email or the password was wrong.

### NFR-002 · approved · source: requirements:nonfunctional:NFR-002

[security] Role-based access control must be enforced across the whole tool, not just at sign-in.

Access to data and actions is confined to what a user's role permits: managers can see only their own data and that of their direct reports, employees cannot reach HR Admin functions, and feedback is visible only to people entitled to see it, with other attempts denied.

### NFR-003 · approved · source: requirements:nonfunctional:NFR-003

[privacy] Only performance-management-relevant fields are collected and stored for employee records, whether created in-app or via CSV import.

When an employee record is created in the app or imported from CSV, only fields relevant to performance management are collected and stored.

### NFR-004 · approved · source: requirements:nonfunctional:NFR-004

[compliance] System is designed to GDPR-level standards for sensitive, multi-region performance data, including residency, access, export, erasure and consent handling.

The system is designed to GDPR-level standards for sensitive, multi-region performance data, keeping personal data in a chosen region (for example the EU) and supporting access, export, erasure and consent handling. Erasure removes or anonymises personal data in line with the organisation's retention policy. (This is traceability for a human to confirm, not legal advice.)

### NFR-005 · approved · source: requirements:nonfunctional:NFR-005

[performance] Dashboards and reports must stay responsive for a few thousand employees via caching of expensive aggregate views.

Dashboards and summary views remain responsive for an organisation of a few thousand employees, with expensive org-wide completion and rating-distribution results cached rather than recomputed on every view.

### NFR-006 · approved · source: requirements:nonfunctional:NFR-006

[performance] Batch-style work must run as background jobs, not inline with user requests.

Bulk CSV import and update, scheduled reminders and sending many notifications run as background jobs so they do not block a user's request.

### NFR-007 · approved · source: requirements:nonfunctional:NFR-007

[scalability] System must support a single organisation of up to a few thousand employees.

The system supports a single organisation of up to a few thousand employees along with their reporting hierarchy, goals and feedback. Target: up to a few thousand employees in one organization.

### NFR-008 · approved · source: requirements:nonfunctional:NFR-008

[compatibility] Delivered as a responsive web app for desktop and mobile browsers; no native mobile apps in this version.

The application is delivered as a responsive web app usable on desktop and mobile browsers; native mobile apps are not provided in this version.

### NFR-009 · approved · source: requirements:nonfunctional:NFR-009

[maintainability] CSV import failures must be isolated to the failing rows without corrupting valid records.

A CSV import that contains invalid or missing required fields rejects only the failing rows and reports which rows failed and why, without partially corrupting valid records.
<!-- sdlc:auto:end narrative -->

<!-- sdlc:auto:start summary -->
**Requirements version:** v2  
**Delivery scope:** lightweight  
**Approved:** 2026-12-29

**Capabilities in scope:** Goal and objective setting and tracking (OKR-style), Personal dashboard of own goals and progress, Writing and viewing continuous feedback, Employee profile records

**Approved technology stack:**

| Layer | Choice | Rationale |
|---|---|---|
| backend | FastAPI | The core work here is business logic over structured data: cycle phases, approval flows, RBAC permissions, HRIS sync, CSV import and scheduled notifications. FastAPI is a clean fit for building those APIs, and its Python base makes the reporting/aggregation and CSV/PDF generation straightforward. Its request validation also helps enforce the data minimisation and strict input handling your GDPR-level standard calls for. |
| cloud | AWS | A multi-region workforce under GDPR needs data kept in a chosen region (e.g. EU) with a clear data-residency and deletion story, and AWS gives you that control plus managed PostgreSQL (RDS), file storage (S3) and the networking to lock an internal tool down. It is the most broadly supported option, which keeps an internal corporate tool easy to host, secure and hand over. |
| database | PostgreSQL | Your data is highly relational — employees, reporting hierarchy, goals, review cycles, assessments, feedback, ratings — and correctness matters for sensitive performance records. PostgreSQL enforces those relationships and transactions reliably, handles the hierarchy and rating-distribution queries your HR reports need, and its row-level controls and auditability support the GDPR access/erasure requirements. At a few thousand employees it runs comfortably without tuning. |
| frontend | React | Your app is form-heavy and interactive: goal trees, review forms with configurable templates and rating scales, 360 rater selection, and three role-specific dashboards with charts and exports. React handles this kind of stateful, role-aware interface well, and because the directory, review cycles and templates are all admin-configurable, you need a UI that renders dynamic forms rather than fixed pages. It is also the most widely known choice, so staffing and future maintenance of an internal tool stay easy. |
<!-- sdlc:auto:end summary -->

<!-- sdlc:auto:start epics -->
## EPIC-001: Authentication and Role-Based Access Control

Users sign in to the internal tool with email and password, and the system enforces role-based permissions across the three primary roles (Employee, Manager, HR Admin). SSO (SAML/OAuth) was discussed in the understanding but is out of scope for this Lightweight MVP; email/password only is delivered here.

### US-001: Sign in with email and password

**Priority:** critical

> As a registered user (Employee, Manager or HR Admin), I want to log in with my email address and password, so that I can securely access the performance management application.

| ID | Given | When | Then |
|---|---|---|---|
| AC-001 | I am a registered user on the login page | I enter my correct email and password and submit | I am authenticated and taken to my role-appropriate landing page |
| AC-002 | I am on the login page | I enter an incorrect email or password | I am denied access and shown an error message without revealing which field was wrong |
| AC-003 | SSO (SAML/OAuth) was raised as an open assumption | this MVP version is delivered | only email/password authentication is available and SSO is deferred to a later version (assumption: SSO out of scope for this version) |

### US-002: Role-based access enforcement

**Priority:** critical

> As a security-conscious organization, I want each user's access to be governed by their assigned role, so that people can only see and do what their role permits.

| ID | Given | When | Then |
|---|---|---|---|
| AC-004 | a user is assigned the Employee role | they attempt to access HR Admin functions such as managing the employee directory | the system denies access |
| AC-005 | a user is assigned the Manager role | they view goals and feedback | they can see their own data and that of their direct reports but not unrelated employees |
| AC-006 | a user is assigned the HR Admin role | they access administrative functions | they can manage employee profiles and the reporting hierarchy (assumption: exact permission matrix per role to be refined) |

### US-018: Add help text under sign-in email field

**Priority:** low

> As a registered user, I want to see a short help text under the email field on the sign-in page, so that I know to use my work email address when signing in.

| ID | Given | When | Then |
|---|---|---|---|
| AC-041 | the sign-in page is open | the page renders | a help text reading 'Use your work email address.' is displayed directly under the email field |
| AC-042 | the sign-in page is open | I enter my email and password and submit as before | sign-in behaves exactly as it did before, unaffected by the added help text |

## EPIC-002: Employee Profile Records and Reporting Hierarchy

HR Admins maintain employee profile records and the reporting hierarchy directly in the app and via CSV bulk import/update. HRIS sync was raised as an open assumption but is out of scope for this Lightweight MVP; CSV import plus in-app management are delivered.

### US-003: Create and edit employee profiles

**Priority:** high

> As a HR Admin, I want to create and update employee profile records in the app, so that the directory of employees is accurate and up to date.

| ID | Given | When | Then |
|---|---|---|---|
| AC-007 | I am an HR Admin on the employee directory | I create a new employee profile with required fields (e.g. name, email, role) | the profile is saved and the employee appears in the directory |
| AC-008 | an existing employee profile | I edit and save a field | the updated value is persisted and reflected wherever the profile is shown |
| AC-009 | data minimisation is required under GDPR-level standards | a profile is created | only fields relevant to performance management are collected |

### US-004: Maintain reporting hierarchy

**Priority:** high

> As a HR Admin, I want to assign each employee a manager and define the reporting structure, so that managers can see the right direct reports and the org structure is accurate.

| ID | Given | When | Then |
|---|---|---|---|
| AC-010 | an employee profile | I assign a manager to that employee | the employee appears as a direct report under that manager |
| AC-011 | an employee already has a manager assigned | I change the manager assignment | the reporting hierarchy updates for both the previous and new manager |

### US-005: Bulk import and update employees via CSV

**Priority:** medium

> As a HR Admin, I want to bulk import and update employee records and reporting relationships via CSV, so that I can onboard or update many employees at once without manual entry.

| ID | Given | When | Then |
|---|---|---|---|
| AC-012 | I am an HR Admin with a correctly formatted CSV file | I upload the file | new employees are created and existing ones updated, and I see a summary of records processed |
| AC-013 | a CSV file with invalid or missing required fields | I upload it | the system rejects the invalid rows and reports which rows failed and why, without partially corrupting valid records |
| AC-014 | HRIS sync was raised as an open assumption | this MVP version is delivered | only CSV import and in-app management are supported and HRIS integration is deferred (assumption: HRIS sync out of scope for this version) |

### US-006: View own employee profile

**Priority:** medium

> As a Employee, I want to view my own profile record, so that I can confirm my details and reporting line are correct.

| ID | Given | When | Then |
|---|---|---|---|
| AC-015 | I am a logged-in employee | I open my profile | I see my own profile details and my assigned manager |

## EPIC-003: Goal and Objective Setting and Tracking (OKR-style)

Employees set OKR-style goals and objectives with measurable key results, track and update progress over time, and managers can view and approve their direct reports' goals.

### US-007: Create goals and objectives

**Priority:** critical

> As a Employee, I want to create objectives with measurable key results, so that I have clear, trackable goals for my performance.

| ID | Given | When | Then |
|---|---|---|---|
| AC-016 | I am a logged-in employee | I create an objective with a title, description and one or more key results | the goal is saved and listed among my goals |
| AC-017 | I am creating a goal | I submit without a title or any key result | the system prevents saving and tells me which fields are required |

### US-008: Track and update goal progress

**Priority:** high

> As a Employee, I want to update the progress of my goals and key results, so that my goal status reflects my current work.

| ID | Given | When | Then |
|---|---|---|---|
| AC-018 | an existing goal with key results | I update a key result's progress value or status | the goal's overall progress recalculates and is saved |
| AC-019 | a goal I own | I mark it complete or closed | its status changes and it is reflected in my dashboard |

### US-009: Manager review of direct reports' goals

**Priority:** high

> As a Manager, I want to view and approve the goals of my direct reports, so that I can ensure their objectives are aligned and agreed.

| ID | Given | When | Then |
|---|---|---|---|
| AC-020 | I am a manager with direct reports | I open a direct report's goals | I can see their objectives, key results and current progress |
| AC-021 | a direct report has submitted a goal for approval | I approve or request changes to it | the goal's approval status updates and the employee can see the outcome |
| AC-022 | I am a manager | I attempt to view goals of an employee who is not my direct report | access is denied |

## EPIC-004: Personal Dashboard of Goals and Progress

Each user sees a personal dashboard summarising their own goals and progress. Org-wide and aggregate reporting from the fuller vision is out of scope for this Lightweight MVP.

### US-010: View personal goals and progress dashboard

**Priority:** high

> As a Employee, I want a dashboard that summarises my goals and their progress, so that I can see my performance status at a glance.

| ID | Given | When | Then |
|---|---|---|---|
| AC-023 | I am a logged-in user with goals | I open my dashboard | I see my active goals with their progress and status |
| AC-024 | I have no goals yet | I open my dashboard | I see an empty state prompting me to create a goal |
| AC-025 | I update a goal's progress | I return to my dashboard | the dashboard reflects the updated progress |

## EPIC-005: Continuous Feedback

Employees and managers can write continuous feedback for colleagues, request feedback, and view feedback they have given and received. Peer/manager continuous feedback supports an ongoing performance conversation outside of formal review cycles.

### US-011: Write feedback for a colleague

**Priority:** high

> As a Employee or Manager, I want to write feedback for a colleague at any time, so that I can recognise good work or offer constructive input continuously.

| ID | Given | When | Then |
|---|---|---|---|
| AC-026 | I am a logged-in user | I select a colleague and submit feedback text | the feedback is saved and associated with that colleague |
| AC-027 | I am writing feedback | I submit with empty content | the system prevents saving and prompts me to enter feedback |

### US-012: Request feedback

**Priority:** medium

> As a Employee or Manager, I want to request feedback from a colleague, so that I can gather input relevant to my performance.

| ID | Given | When | Then |
|---|---|---|---|
| AC-028 | I am a logged-in user | I request feedback from a chosen colleague | a feedback request is recorded and the colleague can see and respond to it |
| AC-029 | a colleague has responded to my request | I view the request | I can see their submitted feedback |

### US-013: View feedback given and received

**Priority:** high

> As a Employee, I want to view the feedback I have received and given, so that I can reflect on and act upon it.

| ID | Given | When | Then |
|---|---|---|---|
| AC-030 | I have received feedback | I open my feedback view | I see the feedback addressed to me |
| AC-031 | I have written feedback for others | I open my feedback view | I can see the feedback I have given |
| AC-032 | I am a user | I attempt to view feedback addressed to another employee that I am not entitled to see | access is denied |

## EPIC-006: In-App Notifications

The system surfaces in-app notifications for relevant events such as feedback requests and goal updates. Email notifications were part of the broader understanding but email delivery is out of scope for this Lightweight MVP; in-app notifications only are delivered.

### US-014: Receive in-app notifications

**Priority:** medium

> As a logged-in user, I want to receive in-app notifications for feedback requests and goal updates relevant to me, so that I stay aware of actions I need to take.

| ID | Given | When | Then |
|---|---|---|---|
| AC-033 | a colleague sends me a feedback request | I am logged in | I see an in-app notification about the request |
| AC-034 | I have unread notifications | I open the notifications area and view one | it is marked as read |
| AC-035 | email notifications were raised as an assumption | this MVP version is delivered | only in-app notifications are provided and email delivery is deferred (assumption: email notifications out of scope for this version) |

## EPIC-007: GDPR-Level Data Protection

Because the workforce is multi-region and performance data is sensitive, the system is designed to GDPR-level standards: data minimisation, the ability for employees to access/export their own data, and support for erasure requests and consent handling.

### US-015: Access and export own personal data

**Priority:** high

> As a Employee, I want to access and export the personal data the system holds about me, so that I can exercise my data access rights under GDPR-level standards.

| ID | Given | When | Then |
|---|---|---|---|
| AC-036 | I am a logged-in employee | I request a copy of my personal data | the system provides my profile, goals and feedback data in an exportable format |

### US-016: Handle data erasure requests

**Priority:** high

> As a HR Admin, I want to action an employee's data erasure request, so that the organization meets its GDPR-level erasure obligations.

| ID | Given | When | Then |
|---|---|---|---|
| AC-037 | an employee has requested erasure and the request is approved | I action the erasure for that employee | their personal data is removed or anonymised in accordance with the organization's retention policy |
| AC-038 | an erasure has been actioned | I look up that employee | their personal data is no longer accessible in the application |

### US-017: Consent and data minimisation

**Priority:** medium

> As a organization subject to GDPR-level standards, I want the system to collect only necessary data and record consent where required, so that personal data processing is lawful and minimised.

| ID | Given | When | Then |
|---|---|---|---|
| AC-039 | the application collects employee personal data | a record is created or imported | only fields necessary for performance management are stored (data minimisation) |
| AC-040 | consent is required for a given processing purpose | an employee's data is processed for that purpose | the relevant consent status is recorded and retrievable |
<!-- sdlc:auto:end epics -->
