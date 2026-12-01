"""Integration tests for POST /admin/imports and GET /admin/imports/{job_id}
(AC-012, AC-013, AC-014).

One test per reviewed test case: TC-074, TC-076, TC-078, TC-081.

Credentials for every account this file creates are generated at run time
(never written as literals), the same way test_admin_employees.py,
test_us002_rbac.py and test_data_minimisation.py do for the same reason.

The schemas.py / models.py source is not readable from this step, so the
exact field names of the import job response (the job id, the summary
counts, and the per-row failure entries) are not known ahead of time. These
tests locate them defensively: the job id the way test_us002_rbac.py and
test_data_minimisation.py already do (job_id or id), the summary counts by
trying the plausible key names, and a row's failure reason by searching the
whole response body for a row/line entry that carries a "reason" string.
This is noted again in the report's risk field.
"""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _hr_token(client: TestClient, seeded: dict) -> str:
    return _login(client, seeded["hr_admin_email"], seeded["password"])


def _csv_bytes(header: list[str], rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def _upload(client: TestClient, token: str, filename: str, csv_bytes: bytes):
    return client.post(
        "/admin/imports",
        headers=_auth(token),
        files={"file": (filename, csv_bytes, "text/csv")},
    )


def _job_id(upload_body: dict) -> Any:
    return upload_body.get("job_id") or upload_body.get("id")


def _lookup(body: dict, *candidates: str) -> Any:
    """Return the first present value among several candidate dotted paths,
    since the exact summary field names are not known ahead of time (see the
    module docstring)."""
    for path in candidates:
        node: Any = body
        found = True
        for part in path.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                found = False
                break
        if found:
            return node
    raise AssertionError(f"none of {candidates} found in {body}")


def _iter_dicts(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _iter_dicts(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _iter_dicts(item)


def _failure_reason_for_row(body: dict, row_number: int) -> str | None:
    """Search the whole response body for a per-row failure entry (however it
    is named) that identifies this CSV row and carries a reason, and return
    that reason."""
    for entry in _iter_dicts(body):
        if "reason" not in entry:
            continue
        for key in ("row", "row_number", "line", "line_number", "index"):
            if entry.get(key) == row_number:
                return str(entry["reason"])
    return None


# ---------------------------------------------------------------------------
# AC-012
# ---------------------------------------------------------------------------


def test_tc074_valid_csv_creates_new_employees_and_updates_existing_ones(
    client: TestClient, seeded: dict
) -> None:
    hr_token = _hr_token(client, seeded)

    # Preconditions: employees E100 and E101 already exist in the directory,
    # created through the supported manual-creation endpoint. Their actual
    # (integer) ids stand in for the case's E100/E101 labels, since the
    # schema's primary key is an integer id rather than a string code.
    create_e100 = client.post(
        "/admin/employees",
        headers=_auth(hr_token),
        json={
            "name": "Original E100",
            "email": "e100.original@example.com",
            "role": "Engineer",
        },
    )
    assert create_e100.status_code == 201, create_e100.text
    e100_id = create_e100.json()["id"]

    create_e101 = client.post(
        "/admin/employees",
        headers=_auth(hr_token),
        json={
            "name": "Original E101",
            "email": "e101.original@example.com",
            "role": "Designer",
        },
    )
    assert create_e101.status_code == 201, create_e101.text
    e101_id = create_e101.json()["id"]

    csv_bytes = _csv_bytes(
        ["id", "name", "email", "role"],
        [
            ["", "Alice Chen", "alice.chen@example.com", "Engineer"],
            ["", "Bob Ray", "bob.ray@example.com", "Designer"],
            ["", "Carla Diaz", "carla.diaz@example.com", "Analyst"],
            [str(e100_id), "Dan Lee", "dan.lee@example.com", "Senior Engineer"],
            [str(e101_id), "Eva Moss", "eva.moss@example.com", "Senior Designer"],
        ],
    )

    upload = _upload(client, hr_token, "bulk_import_valid.csv", csv_bytes)
    assert upload.status_code == 202, upload.text
    upload_body = upload.json()
    job_id = _job_id(upload_body)
    assert job_id, upload.text

    status_response = client.get(f"/admin/imports/{job_id}", headers=_auth(hr_token))
    assert status_response.status_code == 200, status_response.text
    summary_body = status_response.json()

    created = _lookup(summary_body, "summary.created", "created", "employees_created")
    updated = _lookup(summary_body, "summary.updated", "updated", "employees_updated")
    failed = _lookup(summary_body, "summary.failed", "failed", "rows_failed")

    assert created == 3, summary_body
    assert updated == 2, summary_body
    assert failed == 0, summary_body

    listing = client.get("/admin/employees", headers=_auth(hr_token))
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]

    for email in (
        "alice.chen@example.com",
        "bob.ray@example.com",
        "carla.diaz@example.com",
    ):
        match = next(item for item in items if item["email"] == email)
        assert match, items

    e100_match = next(item for item in items if item["id"] == e100_id)
    assert e100_match["name"] == "Dan Lee"
    assert e100_match["email"] == "dan.lee@example.com"
    assert e100_match["role"] == "Senior Engineer"

    e101_match = next(item for item in items if item["id"] == e101_id)
    assert e101_match["name"] == "Eva Moss"
    assert e101_match["email"] == "eva.moss@example.com"
    assert e101_match["role"] == "Senior Designer"


def test_tc076_non_hr_admin_cannot_upload_a_csv_bulk_import(
    client: TestClient, seeded: dict
) -> None:
    employee_token = _login(client, seeded["employee_email"], seeded["password"])

    csv_bytes = _csv_bytes(
        ["name", "email", "role"],
        [["Rosa Kahn", "rosa.kahn@example.com", "Analyst"]],
    )

    upload = _upload(client, employee_token, "bulk_import_employee_attempt.csv", csv_bytes)

    assert upload.status_code == 403, upload.text
    assert "job_id" not in upload.text and '"id"' not in upload.text

    hr_token = _hr_token(client, seeded)
    listing = client.get("/admin/employees", headers=_auth(hr_token))
    assert listing.status_code == 200, listing.text
    emails = [item["email"] for item in listing.json()["items"]]
    assert "rosa.kahn@example.com" not in emails


# ---------------------------------------------------------------------------
# AC-013 / NFR-009
# ---------------------------------------------------------------------------


def test_tc078_csv_with_invalid_rows_is_partially_rejected_without_corrupting_valid_rows(
    client: TestClient, seeded: dict
) -> None:
    hr_token = _hr_token(client, seeded)

    # Header is row1; row2 is valid, row3 is missing its email, row4 is
    # missing its role, matching the case's row numbering.
    csv_bytes = _csv_bytes(
        ["name", "email", "role"],
        [
            ["Ivy Tran", "ivy.tran@example.com", "Analyst"],
            ["Jack Diallo", "", "Analyst"],
            ["Kira Soto", "kira.soto@example.com", ""],
        ],
    )

    upload = _upload(client, hr_token, "bulk_import_mixed.csv", csv_bytes)
    assert upload.status_code == 202, upload.text
    job_id = _job_id(upload.json())
    assert job_id, upload.text

    status_response = client.get(f"/admin/imports/{job_id}", headers=_auth(hr_token))
    assert status_response.status_code == 200, status_response.text
    summary_body = status_response.json()

    processed = _lookup(
        summary_body, "summary.processed", "processed", "summary.created", "created"
    )
    failed = _lookup(summary_body, "summary.failed", "failed", "rows_failed")
    assert processed == 1, summary_body
    assert failed == 2, summary_body

    row3_reason = _failure_reason_for_row(summary_body, 3)
    row4_reason = _failure_reason_for_row(summary_body, 4)
    assert row3_reason is not None, summary_body
    assert row4_reason is not None, summary_body
    assert "missing email" in row3_reason.lower(), row3_reason
    assert "missing role" in row4_reason.lower(), row4_reason

    listing = client.get("/admin/employees", headers=_auth(hr_token))
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    ivy = next(item for item in items if item["email"] == "ivy.tran@example.com")
    assert ivy["name"] == "Ivy Tran"
    assert ivy["role"] == "Analyst"

    names = [item["name"] for item in items]
    assert "Jack Diallo" not in names
    assert "Kira Soto" not in names
    emails = [item["email"] for item in items]
    assert "kira.soto@example.com" not in emails


# ---------------------------------------------------------------------------
# AC-014
# ---------------------------------------------------------------------------


def test_tc081_employee_management_is_only_possible_via_manual_and_csv_import(
    client: TestClient, seeded: dict
) -> None:
    hr_token = _hr_token(client, seeded)

    manual = client.post(
        "/admin/employees",
        headers=_auth(hr_token),
        json={
            "name": "Priya Nair",
            "email": "priya.nair@example.com",
            "role": "Analyst",
        },
    )
    assert manual.status_code == 201, manual.text

    csv_bytes = _csv_bytes(
        ["name", "email", "role"],
        [["Quinn Walsh", "quinn.walsh@example.com", "Analyst"]],
    )
    upload = _upload(client, hr_token, "bulk_import_scope_check2.csv", csv_bytes)
    assert upload.status_code == 202, upload.text
    job_id = _job_id(upload.json())
    assert job_id, upload.text

    status_response = client.get(f"/admin/imports/{job_id}", headers=_auth(hr_token))
    assert status_response.status_code == 200, status_response.text
    summary_body = status_response.json()

    processed = _lookup(
        summary_body, "summary.processed", "processed", "summary.created", "created"
    )
    failed = _lookup(summary_body, "summary.failed", "failed", "rows_failed")
    assert processed == 1, summary_body
    assert failed == 0, summary_body

    listing = client.get("/admin/employees", headers=_auth(hr_token))
    assert listing.status_code == 200, listing.text
    emails = [item["email"] for item in listing.json()["items"]]
    assert "priya.nair@example.com" in emails
    assert "quinn.walsh@example.com" in emails
