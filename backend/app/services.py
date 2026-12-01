"""The backing services this application is configured to reach.

Each entry maps a service to the environment variable that addresses it. The value
comes from docker-compose.yml through .env.example, so the health check reports
what the running deployment can actually reach.
"""

import csv
import io
import os
import re
import secrets
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.errors import (
    EMPLOYEE_ALREADY_ERASED,
    EMPLOYEE_NOT_FOUND,
    FEEDBACK_RECIPIENT_NOT_FOUND,
    GOAL_NOT_FOUND,
    GOAL_NOT_OWNED,
    KEY_RESULT_NOT_FOUND,
)
from app.models import (
    AuditLog,
    Consent,
    CsvImportJob,
    Employee,
    Feedback,
    FeedbackRequest,
    Goal,
    KeyResult,
)
from app.schemas import (
    ConsentRequest,
    FeedbackCreate,
    FeedbackRequestCreate,
    GoalCreate,
    GoalSubmitRequest,
    KeyResultUpdate,
    ManagerSummary,
    MeResponse,
)
from app.security import hash_password, verify_password
from app.storage import new_key, read_bytes, save_bytes

# The only employee fields performance management needs (AC-039, NFR-003):
# identity, role and reporting line. Creation -- whether through POST
# /admin/employees or a future bulk import -- goes through
# ``create_employee`` below, so neither path can smuggle an extra column
# (an address, a date of birth, a salary, ...) into the stored record: a key
# outside this set is simply not read, regardless of what the caller sent.
EMPLOYEE_MINIMISED_FIELDS = {"name", "email", "role", "manager_id"}

SERVICES = {
    "redis-queue": "REDIS_URL",
    "redis": "REDIS_URL",
}


def configured_services() -> dict[str, bool]:
    """Each service mapped to whether its connection variable is set."""
    return {name: bool(os.getenv(var)) for name, var in SERVICES.items()}


# A pre-computed bcrypt hash of an unguessable value, used only to keep the
# cost of an unknown-email login attempt the same as a known-email one.
_DUMMY_HASH = "$2b$12$CwTycUXWue0Thq9StjUM0uJ8i6jkT1o0RxReJq8g8LRbgs2RK0UMi"


def authenticate_employee(db: Session, email: str, password: str) -> Employee | None:
    """Verify an email/password pair (AC-001, AC-002).

    Returns the matching employee only when the email is known and the
    password matches its stored hash; otherwise returns ``None`` so the
    caller can raise a single generic error regardless of which check failed
    (NFR-001).
    """
    employee = db.query(Employee).filter(Employee.email == email).first()
    if employee is None:
        # Still run a hash comparison so a valid vs. unknown email cannot be
        # told apart by response timing.
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, employee.password_hash):
        return None
    return employee


def get_manager_summary(db: Session, employee: Employee) -> ManagerSummary | None:
    """The assigned manager's summary for ``employee``, or ``None`` when the
    employee has no manager, or its referenced manager row no longer exists
    (AC-015)."""
    if not employee.manager_id:
        return None
    manager_row = db.get(Employee, employee.manager_id)
    if manager_row is None:
        return None
    return ManagerSummary(
        id=manager_row.id,
        name=manager_row.name,
        email=manager_row.email,
        role=manager_row.role,
    )


def build_me_response(db: Session, employee: Employee) -> MeResponse:
    """The caller's own profile plus their assigned manager (AC-015)."""
    return MeResponse(
        id=employee.id,
        name=employee.name,
        email=employee.email,
        role=employee.role,
        status=employee.status,
        created_at=employee.created_at,
        updated_at=employee.updated_at,
        manager=get_manager_summary(db, employee),
    )


def create_employee(db: Session, data: dict) -> Employee:
    """Persist a new employee record from ``data``, keeping only the fields
    performance management needs (AC-039, NFR-003).

    ``data`` is a plain mapping -- the validated body of POST
    /admin/employees today, and in the same shape a future CSV-import row
    would take -- and any key outside ``EMPLOYEE_MINIMISED_FIELDS`` is
    ignored here, so data minimisation holds at the service layer even if a
    looser caller passed through more than the schema allows. Callers are
    expected to have already checked ``email``/``manager_id`` uniqueness and
    existence; this function only shapes and stores the row.
    """
    allowed = {k: v for k, v in data.items() if k in EMPLOYEE_MINIMISED_FIELDS}
    employee = Employee(
        name=allowed["name"],
        email=allowed["email"],
        role=allowed["role"],
        manager_id=allowed.get("manager_id"),
        status="active",
        # No login/invite flow exists yet for admin-created profiles; a
        # random, never-disclosed hash satisfies the non-nullable column
        # until that flow lands.
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def record_consent(db: Session, employee: Employee, body: ConsentRequest) -> Consent:
    """Record or update ``employee``'s own consent status for
    ``body.purpose`` (AC-040).

    One row per ``(employee_id, purpose)``: recording the same purpose again
    updates its existing row's ``status`` and ``recorded_at`` rather than
    adding a duplicate, so the status retrieved for that purpose afterwards
    is always this single current one.
    """
    consent = (
        db.query(Consent)
        .filter(Consent.employee_id == employee.id, Consent.purpose == body.purpose)
        .first()
    )
    if consent is None:
        consent = Consent(employee_id=employee.id, purpose=body.purpose, status=body.status)
        db.add(consent)
    else:
        consent.status = body.status
        consent.recorded_at = datetime.now(UTC)
    db.commit()
    db.refresh(consent)
    return consent


def create_goal(db: Session, employee: Employee, body: GoalCreate) -> Goal:
    """Persist a new objective with its key results for ``employee``
    (AC-016). A missing title or an empty key-results list never reaches
    here: ``GoalCreate`` already rejects both with a 422 (AC-017)."""
    goal = Goal(employee_id=employee.id, title=body.title, description=body.description)
    goal.key_results = [
        KeyResult(title=kr.title, target_value=kr.target_value) for kr in body.key_results
    ]
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def _key_result_progress(key_result: KeyResult) -> float:
    """One key result's own completion percentage, clamped to 0-100.

    A key result with a target tracks how far ``current_value`` has reached
    it; one with no target (progress tracked by status alone) is complete
    (100) once marked ``"completed"`` and 0 otherwise.
    """
    if not key_result.target_value:
        return 100.0 if key_result.status == "completed" else 0.0
    ratio = key_result.current_value / key_result.target_value
    return max(0.0, min(100.0, ratio * 100))


def _recalculate_goal_progress(goal: Goal) -> float:
    """A goal's overall progress: the average of its key results' own
    percentages (AC-018). A goal with no key results has no progress to
    average, so it stays at 0."""
    if not goal.key_results:
        return 0.0
    total = sum(_key_result_progress(kr) for kr in goal.key_results)
    return total / len(goal.key_results)


def update_key_result(
    db: Session, employee: Employee, goal_id: str, key_result_id: str, body: KeyResultUpdate
) -> Goal:
    """Update one key result's progress value, its status, or both, and
    recalculate and save its parent goal's overall progress (AC-018).

    Raises ``GOAL_NOT_FOUND`` when ``goal_id`` names no goal,
    ``GOAL_NOT_OWNED`` when it belongs to someone other than ``employee``,
    and ``KEY_RESULT_NOT_FOUND`` when ``key_result_id`` does not belong to
    that goal.
    """
    goal = db.get(Goal, goal_id)
    if goal is None:
        raise GOAL_NOT_FOUND.raise_as_http()
    if goal.employee_id != employee.id:
        raise GOAL_NOT_OWNED.raise_as_http()

    key_result = next((kr for kr in goal.key_results if kr.id == key_result_id), None)
    if key_result is None:
        raise KEY_RESULT_NOT_FOUND.raise_as_http()

    if body.current_value is not None:
        key_result.current_value = body.current_value
    if body.status is not None:
        key_result.status = body.status
    db.add(key_result)

    goal.progress = _recalculate_goal_progress(goal)
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def submit_goal(db: Session, employee: Employee, goal_id: str, body: GoalSubmitRequest) -> Goal:
    """Mark a goal the caller owns as complete or closed, so the change is
    reflected on their dashboard (AC-019).

    Raises ``GOAL_NOT_FOUND`` when ``goal_id`` names no goal, and
    ``GOAL_NOT_OWNED`` when it belongs to someone other than ``employee``.
    """
    goal = db.get(Goal, goal_id)
    if goal is None:
        raise GOAL_NOT_FOUND.raise_as_http()
    if goal.employee_id != employee.id:
        raise GOAL_NOT_OWNED.raise_as_http()

    goal.status = body.status
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def write_feedback(db: Session, author: Employee, body: FeedbackCreate) -> Feedback:
    """Persist feedback authored by ``author`` about the chosen colleague
    (AC-026). Empty content never reaches here: ``FeedbackCreate`` already
    rejects it with a 422 (AC-027). The recipient must be a real employee;
    an unknown ``recipient_id`` raises ``FEEDBACK_RECIPIENT_NOT_FOUND``.

    When ``body.request_id`` names a feedback request (US-012; AC-028), the
    matching ``FeedbackRequest`` is updated with this feedback's content and
    marked ``"responded"``, so the requester can later see it (AC-029). An
    unknown or mismatched ``request_id`` is not an error here: feedback can
    still be written without a recognised request to answer.
    """
    recipient = db.get(Employee, body.recipient_id)
    if recipient is None:
        raise FEEDBACK_RECIPIENT_NOT_FOUND.raise_as_http()

    feedback = Feedback(
        author_id=author.id,
        recipient_id=body.recipient_id,
        request_id=body.request_id,
        content=body.content,
    )
    db.add(feedback)

    if body.request_id:
        request = db.get(FeedbackRequest, body.request_id)
        if request is not None and request.recipient_id == author.id:
            now = datetime.now(UTC)
            request.status = "responded"
            request.response_content = body.content
            request.responded_at = now
            db.add(request)

    db.commit()
    db.refresh(feedback)
    return feedback


def create_feedback_request(
    db: Session, requester: Employee, body: FeedbackRequestCreate
) -> FeedbackRequest:
    """Record a request that ``requester`` asks a chosen colleague for
    feedback (AC-028). The requester is always the signed-in caller, never
    an id the request body could supply. The recipient must be a real
    employee; an unknown ``recipient_id`` raises
    ``FEEDBACK_RECIPIENT_NOT_FOUND``."""
    recipient = db.get(Employee, body.recipient_id)
    if recipient is None:
        raise FEEDBACK_RECIPIENT_NOT_FOUND.raise_as_http()

    request = FeedbackRequest(
        requester_id=requester.id,
        recipient_id=body.recipient_id,
        message=body.message,
        status="pending",
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request


def get_feedback_request_for_requester(
    db: Session, requester: Employee, request_id: str
) -> FeedbackRequest | None:
    """The feedback request ``request_id`` as its own requester would see it
    (AC-029): once the colleague has responded, this carries their submitted
    feedback. Returns ``None`` when ``request_id`` does not exist or belongs
    to a different requester, so a caller can turn that into a 404 without
    revealing whether the request exists for someone else."""
    return (
        db.query(FeedbackRequest)
        .filter(FeedbackRequest.id == request_id, FeedbackRequest.requester_id == requester.id)
        .first()
    )


def direct_reports(db: Session, manager_id: str) -> list[Employee]:
    """Every employee currently reporting to ``manager_id``, by name.

    This is the live reporting hierarchy: it is never stored separately, so
    assigning or changing an employee's ``manager_id`` (PATCH
    /admin/employees/{id}) is immediately reflected for both the employee's
    previous manager (who stops appearing here) and their new one (who starts
    appearing here) without any further bookkeeping (AC-010, AC-011).
    """
    return (
        db.query(Employee).filter(Employee.manager_id == manager_id).order_by(Employee.name).all()
    )


def erase_employee(db: Session, actor: Employee, employee_id: str) -> Employee:
    """Action an approved GDPR erasure request for ``employee_id`` (AC-037).

    Removes/anonymises the employee's personal data in line with retention
    policy: their name and email are replaced with non-identifying values,
    their password hash is replaced with an unusable one (so the erased
    account can no longer authenticate), and ``status``/``erased_at`` record
    that the erasure has happened. The reporting line (``manager_id``) is
    organisational data, not personal data, and is left untouched.

    Raises ``EMPLOYEE_NOT_FOUND`` when ``employee_id`` does not exist, and
    ``EMPLOYEE_ALREADY_ERASED`` when it has already been actioned, so an
    erasure is never actioned twice (idempotent from the caller's point of
    view: the second call fails loudly rather than re-anonymising already
    anonymised data).

    Writes one ``audit_logs`` row recording that the erasure was performed,
    by whom and when -- the durable evidence the organisation keeps even
    though the employee's own personal data is no longer accessible
    afterwards (AC-038).
    """
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise EMPLOYEE_NOT_FOUND.raise_as_http()
    if employee.erased_at is not None or employee.status == "erased":
        raise EMPLOYEE_ALREADY_ERASED.raise_as_http()

    now = datetime.now(UTC)
    employee.name = "Erased Employee"
    employee.email = f"erased-{employee.id}@erased.invalid"
    employee.password_hash = hash_password(secrets.token_urlsafe())
    employee.status = "erased"
    employee.erased_at = now

    db.add(
        AuditLog(
            actor_id=actor.id,
            action="employee_erasure",
            target_type="employee",
            target_id=employee.id,
        )
    )
    db.commit()
    db.refresh(employee)
    return employee


# CSV columns POST /admin/imports accepts (US-005, AC-012): the three
# minimised fields every employee needs plus an optional reporting-line
# column, named by email rather than an internal id since a CSV author has
# no reason to know one.
_IMPORT_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_IMPORT_VALID_ROLES = ("employee", "manager", "hr_admin")


def parse_csv_rows(content: bytes) -> list[dict[str, str | None]]:
    """Parse the bytes of an uploaded CSV into one dict per data row, keyed
    by header name (AC-012). A column the file's header lacks simply yields
    ``None`` for every row, which ``validate_csv_import_row`` reports as a
    missing required field rather than raising (AC-013, NFR-009)."""
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def validate_csv_import_row(
    db: Session, row: dict[str, str | None]
) -> tuple[dict | None, list[str]]:
    """Validate one CSV row (AC-012, AC-013, NFR-009).

    Checks that ``name``, ``email`` and ``role`` are present and well-formed,
    and that ``manager_email`` -- when given -- resolves to an existing
    employee. Returns the shaped data to create/update the employee with, or
    the list of reasons the row was rejected; never both, so a caller only
    has to check whether the error list is empty.
    """
    errors: list[str] = []
    name = (row.get("name") or "").strip()
    email = (row.get("email") or "").strip().lower()
    role = (row.get("role") or "").strip().lower()
    manager_email = (row.get("manager_email") or "").strip().lower() or None

    if not name:
        errors.append("name is required")
    if not email:
        errors.append("email is required")
    elif not _IMPORT_EMAIL_RE.match(email):
        errors.append("email is not a valid email address")
    if not role:
        errors.append("role is required")
    elif role not in _IMPORT_VALID_ROLES:
        errors.append("role must be one of employee, manager, hr_admin")

    manager_id = None
    if manager_email:
        manager = db.query(Employee).filter(Employee.email == manager_email).first()
        if manager is None:
            errors.append("manager_email does not exist")
        else:
            manager_id = manager.id

    if errors:
        return None, errors
    return {"name": name, "email": email, "role": role, "manager_id": manager_id}, []


def apply_csv_import_row(db: Session, data: dict) -> str:
    """Create or update the one employee ``data`` describes, matching an
    existing row by email (AC-012). Returns ``"created"`` or ``"updated"``.

    Matching by email rather than an id makes re-importing the same file
    (or arq redelivering the same job twice, NFR-006) safe: the second run
    updates the same row instead of creating a duplicate.
    """
    existing = db.query(Employee).filter(Employee.email == data["email"]).first()
    if existing is None:
        create_employee(db, data)
        return "created"
    existing.name = data["name"]
    existing.role = data["role"]
    if data.get("manager_id") is not None:
        existing.manager_id = data["manager_id"]
    db.add(existing)
    db.commit()
    return "updated"


def create_csv_import_job(
    db: Session, *, uploaded_by: str, content: bytes, filename: str | None
) -> CsvImportJob:
    """Store the uploaded CSV bytes and record a new queued import job for
    it (AC-012, AC-014, NFR-006). The file itself never goes through the
    message queue -- only the job id does (``app.queue.CsvImportJobMessage``)
    -- so the worker reads it back by ``file_key`` instead."""
    key = new_key("csv-imports", filename or "import.csv")
    save_bytes(key, content, content_type="text/csv")
    job = CsvImportJob(
        status="queued",
        uploaded_by=uploaded_by,
        file_key=key,
        total_rows=None,
        created_count=0,
        updated_count=0,
        failed_count=0,
        row_errors=[],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def run_csv_import_job(db: Session, job_id: str) -> CsvImportJob | None:
    """Process a queued CSV import job end to end (AC-012, AC-013, AC-014,
    NFR-006, NFR-009): read the stored file, validate every row, and create
    or update only the rows that pass. A row that fails validation (or
    raises while being saved) never touches the database and never blocks a
    different, valid row from going through -- it is only recorded in
    ``row_errors`` with its row number and why.

    Returns ``None`` when ``job_id`` names no job. Safe to run twice: an
    already ``"completed"`` job is returned unchanged rather than
    reprocessed, and even a full rerun would only re-apply the same
    create/update decisions (matched by email), so arq redelivering this job
    after it already completed is harmless.
    """
    job = db.get(CsvImportJob, job_id)
    if job is None:
        return None
    if job.status == "completed":
        return job

    job.status = "processing"
    db.commit()

    content = read_bytes(job.file_key)
    rows = parse_csv_rows(content)
    created = updated = failed = 0
    row_errors: list[dict] = []

    for row_number, row in enumerate(rows, start=1):
        data, errors = validate_csv_import_row(db, row)
        if errors:
            failed += 1
            row_errors.append(
                {"row_number": row_number, "email": (row.get("email") or None), "errors": errors}
            )
            continue
        try:
            outcome = apply_csv_import_row(db, data)
        except Exception:  # noqa: BLE001 -- one bad row must never abort the batch
            db.rollback()
            failed += 1
            row_errors.append(
                {
                    "row_number": row_number,
                    "email": data["email"],
                    "errors": ["Could not be saved"],
                }
            )
            continue
        if outcome == "created":
            created += 1
        else:
            updated += 1

    job.status = "completed"
    job.total_rows = len(rows)
    job.created_count = created
    job.updated_count = updated
    job.failed_count = failed
    job.row_errors = row_errors
    db.commit()
    db.refresh(job)
    return job


def creates_manager_cycle(db: Session, employee_id: str, candidate_manager_id: str) -> bool:
    """True if ``employee_id`` is an ancestor of ``candidate_manager_id``.

    Walks up the candidate's existing chain of managers; reaching
    ``employee_id`` means assigning ``candidate_manager_id`` as their manager
    would close a reporting loop (AC-011). A dangling/garbled chain simply
    stops the walk rather than looping forever.
    """
    visited: set[str] = set()
    walker = db.get(Employee, candidate_manager_id)
    while walker is not None:
        if walker.id == employee_id:
            return True
        if walker.id in visited:
            break
        visited.add(walker.id)
        walker = db.get(Employee, walker.manager_id) if walker.manager_id else None
    return False
