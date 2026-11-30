"""Unit tests for the CSV bulk import logic behind POST /admin/imports and
GET /admin/imports/{job_id} (AC-012, AC-013, AC-014, NFR-006, NFR-009).

These exercise `app.services.create_csv_import_job` / `run_csv_import_job`
(parsing, per-row validation and the job-status lifecycle) directly against
the database session, rather than the full integration surface (owned by
backend/tests/integration/, not this file).
"""

import csv
import io

from sqlalchemy.orm import Session

from app.models import CsvImportJob, Employee
from app.security import hash_password
from app.services import (
    create_csv_import_job,
    run_csv_import_job,
    validate_csv_import_row,
)


def _employee(
    db: Session,
    *,
    email: str,
    role: str = "employee",
    name: str = "Original Name",
) -> Employee:
    employee = Employee(
        name=name,
        email=email,
        role=role,
        status="active",
        password_hash=hash_password("correct-horse-battery"),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def _hr_admin(db: Session) -> Employee:
    return _employee(db, email="hr.admin@example.com", role="hr_admin", name="HR Admin")


def _csv_bytes(rows: list[dict[str, str]]) -> bytes:
    fieldnames = ["name", "email", "role", "manager_email"]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8")


# ---------------------------------------------------------------------------
# AC-012: new employees are created and existing ones updated, with a
# summary of records processed.
# ---------------------------------------------------------------------------


def test_ac012_creates_new_employees_and_updates_existing_ones(db: Session) -> None:
    admin = _hr_admin(db)
    existing = _employee(db, email="existing@example.com", name="Old Name")

    content = _csv_bytes(
        [
            {
                "name": "New Person",
                "email": "new.person@example.com",
                "role": "employee",
                "manager_email": "",
            },
            {
                "name": "Updated Name",
                "email": "existing@example.com",
                "role": "manager",
                "manager_email": "",
            },
        ]
    )

    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")
    assert job.status == "queued"

    result = run_csv_import_job(db, job.id)

    assert result is not None
    assert result.status == "completed"
    assert result.total_rows == 2
    assert result.created_count == 1
    assert result.updated_count == 1
    assert result.failed_count == 0

    created = db.query(Employee).filter(Employee.email == "new.person@example.com").first()
    assert created is not None

    reloaded = db.get(Employee, existing.id)
    assert reloaded is not None
    assert reloaded.name == "Updated Name"
    assert reloaded.role == "manager"


def test_ac012_manager_email_resolves_the_reporting_relationship(db: Session) -> None:
    admin = _hr_admin(db)
    manager = _employee(db, email="manager@example.com", role="manager", name="Manager")

    content = _csv_bytes(
        [
            {
                "name": "Report",
                "email": "report@example.com",
                "role": "employee",
                "manager_email": "manager@example.com",
            }
        ]
    )
    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")
    run_csv_import_job(db, job.id)

    report = db.query(Employee).filter(Employee.email == "report@example.com").first()
    assert report is not None
    assert report.manager_id == manager.id


def test_ac014_running_an_already_completed_job_again_does_not_duplicate_records(
    db: Session,
) -> None:
    """HRIS sync is out of scope (AC-014): the only re-processing path is
    arq redelivering this MVP's own queued job, which must stay a no-op."""
    admin = _hr_admin(db)
    content = _csv_bytes(
        [{"name": "Once", "email": "once@example.com", "role": "employee", "manager_email": ""}]
    )
    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")

    first = run_csv_import_job(db, job.id)
    second = run_csv_import_job(db, job.id)

    assert first is not None
    assert second is not None
    assert first.created_count == 1
    assert second.created_count == 1
    assert db.query(Employee).filter(Employee.email == "once@example.com").count() == 1


# ---------------------------------------------------------------------------
# AC-013, NFR-009: invalid or missing-required-field rows are rejected and
# reported, without corrupting the valid rows in the same file.
# ---------------------------------------------------------------------------


def test_ac013_nfr009_rejects_invalid_rows_without_corrupting_valid_ones(db: Session) -> None:
    admin = _hr_admin(db)
    content = _csv_bytes(
        [
            {
                "name": "Valid Person",
                "email": "valid@example.com",
                "role": "employee",
                "manager_email": "",
            },
            {
                "name": "",
                "email": "missing-name@example.com",
                "role": "employee",
                "manager_email": "",
            },
            {
                "name": "Bad Role",
                "email": "badrole@example.com",
                "role": "astronaut",
                "manager_email": "",
            },
            {
                "name": "Bad Manager",
                "email": "badmgr@example.com",
                "role": "employee",
                "manager_email": "nope@example.com",
            },
        ]
    )

    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")
    result = run_csv_import_job(db, job.id)

    assert result is not None
    assert result.total_rows == 4
    assert result.created_count == 1
    assert result.failed_count == 3

    assert db.query(Employee).filter(Employee.email == "valid@example.com").first() is not None
    assert db.query(Employee).filter(Employee.email == "missing-name@example.com").first() is None
    assert db.query(Employee).filter(Employee.email == "badrole@example.com").first() is None
    assert db.query(Employee).filter(Employee.email == "badmgr@example.com").first() is None


def test_ac013_reports_which_row_failed_and_why(db: Session) -> None:
    admin = _hr_admin(db)
    content = _csv_bytes(
        [
            {
                "name": "",
                "email": "missing-name@example.com",
                "role": "employee",
                "manager_email": "",
            }
        ]
    )
    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")
    result = run_csv_import_job(db, job.id)

    assert result is not None
    assert len(result.row_errors) == 1
    error = result.row_errors[0]
    assert error["row_number"] == 1
    assert error["email"] == "missing-name@example.com"
    assert "name is required" in error["errors"]


def test_ac013_rejects_a_row_with_an_invalid_email(db: Session) -> None:
    _hr_admin(db)
    data, errors = validate_csv_import_row(
        db, {"name": "Someone", "email": "not-an-email", "role": "employee"}
    )

    assert data is None
    assert "email is not a valid email address" in errors


def test_ac013_rejects_a_row_with_an_unknown_role(db: Session) -> None:
    data, errors = validate_csv_import_row(
        db, {"name": "Someone", "email": "someone@example.com", "role": "astronaut"}
    )

    assert data is None
    assert "role must be one of employee, manager, hr_admin" in errors


def test_ac013_accepts_a_well_formed_row(db: Session) -> None:
    data, errors = validate_csv_import_row(
        db, {"name": "Someone", "email": "someone@example.com", "role": "employee"}
    )

    assert errors == []
    assert data == {
        "name": "Someone",
        "email": "someone@example.com",
        "role": "employee",
        "manager_id": None,
    }


# ---------------------------------------------------------------------------
# Job status lifecycle (AC-012): queued immediately, completed once processed.
# ---------------------------------------------------------------------------


def test_ac012_job_is_queued_immediately_on_upload(db: Session) -> None:
    admin = _hr_admin(db)
    content = _csv_bytes(
        [
            {
                "name": "Someone",
                "email": "someone@example.com",
                "role": "employee",
                "manager_email": "",
            }
        ]
    )

    job = create_csv_import_job(db, uploaded_by=admin.id, content=content, filename="import.csv")

    assert job.status == "queued"
    assert job.total_rows is None
    reloaded = db.get(CsvImportJob, job.id)
    assert reloaded is not None
    assert reloaded.status == "queued"


def test_job_lookup_returns_none_for_an_unknown_job_id(db: Session) -> None:
    assert run_csv_import_job(db, "does-not-exist") is None
