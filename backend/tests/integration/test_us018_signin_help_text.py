"""Integration tests for US-018: the sign-in page's help text is purely
informational and does not change login behaviour (AC-041, AC-042).

One test per reviewed test case: TC-104, TC-106, TC-107.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Employee
from app.security import hash_password


def test_tc104_login_with_personal_email_domain_still_succeeds(
    client: TestClient, db: Session
) -> None:
    """A registered account using a personal email domain (gmail.com) still
    authenticates normally: the help text introduced no domain restriction."""
    password = "Pers0nalP@ss1"
    employee = Employee(
        name="Dave Wilson",
        email="dave.wilson@gmail.com",
        role="employee",
        status="active",
        password_hash=hash_password(password),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)

    response = client.post(
        "/auth/login",
        json={"email": "dave.wilson@gmail.com", "password": password},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["access_token"], str) and body["access_token"]
    assert body["user"]["role"] == "employee"
    assert body["user"]["email"] == "dave.wilson@gmail.com"


def test_tc106_login_success_path_unaffected_by_ui_change(client: TestClient, db: Session) -> None:
    """The sign-in success response contract is exactly as before the help
    text was added: a 200 with an access token and the user's role."""
    password = "Passw0rd!2026"
    employee = Employee(
        name="Alice",
        email="alice@example.com",
        role="employee",
        status="active",
        password_hash=hash_password(password),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)

    response = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": password},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["access_token"], str) and body["access_token"]
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["role"] == "employee"


def test_tc107_login_failure_path_unaffected_by_ui_change(client: TestClient) -> None:
    """An incorrect sign-in attempt (unknown email) is still denied with the
    same generic, non-revealing error as before the help text was added."""
    response = client.post(
        "/auth/login",
        json={"email": "unknown.user@example.com", "password": "Whatever123!"},
    )

    assert response.status_code == 400
    body = response.json()
    assert "email" not in str(body.get("detail", "")).lower()
    assert "password" not in str(body.get("detail", "")).lower()
