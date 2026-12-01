"""Integration tests for POST /goals (AC-016, AC-017) and for key result
progress/status updates and their effect on a goal's own status (AC-018,
AC-019).

One test per reviewed test case: TC-046, TC-048, TC-049, TC-094, TC-095,
TC-098, TC-099, TC-100.

Credentials for every account this file creates are generated at run time
(never written as literals), even where the reviewed case names a specific
password, since only the login outcome and the goal data matter to the
case -- the same approach test_us002_rbac.py and test_me.py take for the
same reason.

The reviewed cases describe each key result as a plain string (for example
"Achieve NPS score of 75"). The implemented POST /goals schema takes
key_results as a list of objects with a title and a target_value (see
test_us002_rbac.py's _create_goal, which notes the exact shape of /goals is
not covered by a readable spec here), so each case's key result string is
sent as that object's title, with a target_value drawn from the figure the
case's own text names.
"""

from __future__ import annotations

import secrets

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Employee
from app.security import hash_password


def _make_employee(
    db: Session,
    *,
    name: str,
    email: str,
    role: str,
    password: str,
) -> Employee:
    employee = Employee(
        name=name,
        email=email,
        role=role,
        status="active",
        password_hash=hash_password(password),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_goal(
    client: TestClient,
    token: str,
    *,
    title: str,
    description: str,
    key_results: list[dict],
) -> dict:
    """Create a goal through the API and return the created GoalOut body.

    The implemented POST /goals schema takes key_results as a list of
    objects with a title and a target_value (see test_us002_rbac.py's
    _create_goal, which notes the exact shape of /goals is not covered by a
    readable spec here); current_value defaults to 0 and is not settable at
    creation, matching the reviewed cases' starting values of 0.
    """
    response = client.post(
        "/goals",
        headers=_auth(token),
        json={"title": title, "description": description, "key_results": key_results},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _kr_id(goal_body: dict, title: str) -> str:
    for kr in goal_body["key_results"]:
        if kr["title"] == title:
            return kr["id"]
    raise AssertionError(f"key result {title!r} not found in {goal_body!r}")


def _goal_and_progress(patch_body: dict) -> tuple[dict, float | None]:
    """The approved spec describes the PATCH key-results response as
    '{goal, progress}'; this unwraps that shape, falling back to the body
    itself if the goal is not nested so the test still reads the fields it
    needs either way."""
    goal = patch_body.get("goal", patch_body)
    progress = patch_body.get("progress", goal.get("progress"))
    return goal, progress


def _find_goal_in_dashboard(payload, title: str):
    """GET /dashboard's exact response shape is not covered by a readable
    spec here, so this walks the payload looking for a goal object by its
    title, wherever the dashboard nests its list of goals."""
    if isinstance(payload, dict):
        if payload.get("title") == title:
            return payload
        for value in payload.values():
            found = _find_goal_in_dashboard(value, title)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_goal_in_dashboard(item, title)
            if found is not None:
                return found
    return None


# ---------------------------------------------------------------------------
# AC-016
# ---------------------------------------------------------------------------


def test_tc046_create_objective_with_key_result_and_see_it_listed(
    client: TestClient, db: Session
) -> None:
    alice_password = secrets.token_urlsafe(16)
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/goals",
        headers=_auth(token),
        json={
            "title": "Increase customer satisfaction",
            "description": "Improve NPS score by Q4",
            "key_results": [{"title": "Achieve NPS score of 75", "target_value": 75}],
        },
    )

    assert response.status_code in (200, 201), response.text
    body = response.json()
    assert body.get("id")
    assert body["title"] == "Increase customer satisfaction"

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    assert "Increase customer satisfaction" in dashboard.text


# ---------------------------------------------------------------------------
# AC-017
# ---------------------------------------------------------------------------


def test_tc048_reject_goal_creation_when_title_is_missing(client: TestClient, db: Session) -> None:
    alice_password = secrets.token_urlsafe(16)
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/goals",
        headers=_auth(token),
        json={
            "title": "",
            "description": "Improve NPS score by Q4",
            "key_results": [{"title": "Achieve NPS score of 75", "target_value": 75}],
        },
    )

    assert response.status_code == 422, response.text
    assert "title" in str(response.json()).lower()

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    assert "Improve NPS score by Q4" not in dashboard.text


def test_tc049_reject_goal_creation_when_no_key_result_is_provided(
    client: TestClient, db: Session
) -> None:
    alice_password = secrets.token_urlsafe(16)
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/goals",
        headers=_auth(token),
        json={
            "title": "Increase customer satisfaction",
            "description": "Improve NPS score by Q4",
            "key_results": [],
        },
    )

    assert response.status_code == 422, response.text
    assert (
        "key_result" in str(response.json()).lower() or "key result" in str(response.json()).lower()
    )

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    assert "Increase customer satisfaction" not in dashboard.text


# ---------------------------------------------------------------------------
# AC-018
# ---------------------------------------------------------------------------


def test_tc094_updating_a_key_result_recalculates_goal_progress(
    client: TestClient, db: Session
) -> None:
    password = secrets.token_urlsafe(16)
    employee = _make_employee(
        db,
        name="Priya Shah",
        email="priya.shah@example.com",
        role="employee",
        password=password,
    )
    token = _login(client, employee.email, password)

    goal_body = _create_goal(
        client,
        token,
        title="Increase quarterly sales",
        description="Grow revenue through new client acquisition",
        key_results=[
            {"title": "Close 50 new deals", "target_value": 50},
            {"title": "Launch 3 marketing campaigns", "target_value": 3},
        ],
    )
    assert goal_body.get("id")
    assert len(goal_body["key_results"]) == 2
    for kr in goal_body["key_results"]:
        assert kr.get("id")
    goal_id = goal_body["id"]
    kr_id = _kr_id(goal_body, "Close 50 new deals")

    response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token),
        json={"current_value": 25},
    )

    assert response.status_code == 200, response.text
    updated_goal, progress = _goal_and_progress(response.json())
    updated_kr = next(kr for kr in updated_goal["key_results"] if kr["id"] == kr_id)
    assert updated_kr["current_value"] == 25
    assert progress is not None and progress > 0

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    dashboard_goal = _find_goal_in_dashboard(dashboard.json(), "Increase quarterly sales")
    assert dashboard_goal is not None, dashboard.text
    assert dashboard_goal.get("progress") == progress


def test_tc095_invalid_key_result_update_is_rejected(client: TestClient, db: Session) -> None:
    password = secrets.token_urlsafe(16)
    employee = _make_employee(
        db,
        name="Priya Shah",
        email="priya.shah.2@example.com",
        role="employee",
        password=password,
    )
    token = _login(client, employee.email, password)

    goal_body = _create_goal(
        client,
        token,
        title="Increase quarterly sales",
        description="Grow revenue through new client acquisition",
        key_results=[
            {"title": "Close 50 new deals", "target_value": 50},
            {"title": "Launch 3 marketing campaigns", "target_value": 3},
        ],
    )
    goal_id = goal_body["id"]
    kr_id = _kr_id(goal_body, "Close 50 new deals")
    before_kr = next(kr for kr in goal_body["key_results"] if kr["id"] == kr_id)
    before_progress = goal_body.get("progress")

    response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token),
        json={"current_value": -10},
    )

    assert response.status_code == 400, response.text

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    dashboard_goal = _find_goal_in_dashboard(dashboard.json(), "Increase quarterly sales")
    assert dashboard_goal is not None, dashboard.text
    assert dashboard_goal.get("progress") == before_progress
    assert before_kr["current_value"] == 0


# ---------------------------------------------------------------------------
# AC-019
# ---------------------------------------------------------------------------


def test_tc098_owner_marks_a_goal_complete(client: TestClient, db: Session) -> None:
    password = secrets.token_urlsafe(16)
    employee = _make_employee(
        db,
        name="Jordan Lee",
        email="jordan.lee@example.com",
        role="employee",
        password=password,
    )
    token = _login(client, employee.email, password)

    goal_body = _create_goal(
        client,
        token,
        title="Improve onboarding process",
        description="Streamline new hire onboarding",
        key_results=[{"title": "Complete onboarding checklist", "target_value": 1}],
    )
    goal_id = goal_body["id"]
    kr_id = _kr_id(goal_body, "Complete onboarding checklist")

    response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token),
        json={"status": "completed"},
    )

    assert response.status_code == 200, response.text
    updated_goal, _progress = _goal_and_progress(response.json())
    updated_kr = next(kr for kr in updated_goal["key_results"] if kr["id"] == kr_id)
    assert updated_kr["status"] == "completed"
    assert "complete" in str(updated_goal.get("status", "")).lower()

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    dashboard_goal = _find_goal_in_dashboard(dashboard.json(), "Improve onboarding process")
    assert dashboard_goal is not None, dashboard.text
    assert "complete" in str(dashboard_goal.get("status", "")).lower()


def test_tc099_owner_marks_a_goal_closed(client: TestClient, db: Session) -> None:
    password = secrets.token_urlsafe(16)
    employee = _make_employee(
        db,
        name="Taylor Brooks",
        email="taylor.brooks@example.com",
        role="employee",
        password=password,
    )
    token = _login(client, employee.email, password)

    goal_body = _create_goal(
        client,
        token,
        title="Reduce support tickets",
        description="Lower support load",
        key_results=[{"title": "Cut tickets by 20%", "target_value": 20}],
    )
    goal_id = goal_body["id"]
    kr_id = _kr_id(goal_body, "Cut tickets by 20%")

    response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token),
        json={"status": "closed"},
    )

    assert response.status_code == 200, response.text
    updated_goal, _progress = _goal_and_progress(response.json())
    updated_kr = next(kr for kr in updated_goal["key_results"] if kr["id"] == kr_id)
    assert updated_kr["status"] == "closed"
    assert updated_goal.get("status") == "closed"

    dashboard = client.get("/dashboard", headers=_auth(token))

    assert dashboard.status_code == 200, dashboard.text
    dashboard_goal = _find_goal_in_dashboard(dashboard.json(), "Reduce support tickets")
    assert dashboard_goal is not None, dashboard.text
    assert dashboard_goal.get("status") == "closed"


def test_tc100_non_owner_cannot_change_another_employees_goal_status(
    client: TestClient, db: Session
) -> None:
    a_password = secrets.token_urlsafe(16)
    employee_a = _make_employee(
        db,
        name="Alex Rivera",
        email="alex.rivera@example.com",
        role="employee",
        password=a_password,
    )
    b_password = secrets.token_urlsafe(16)
    employee_b = _make_employee(
        db,
        name="Blair Chen",
        email="blair.chen@example.com",
        role="employee",
        password=b_password,
    )

    token_a = _login(client, employee_a.email, a_password)
    goal_body = _create_goal(
        client,
        token_a,
        title="Reduce support tickets",
        description="Lower support load",
        key_results=[{"title": "Cut tickets by 20%", "target_value": 20}],
    )
    goal_id = goal_body["id"]
    kr_id = _kr_id(goal_body, "Cut tickets by 20%")

    close_response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token_a),
        json={"status": "closed"},
    )
    assert close_response.status_code == 200, close_response.text

    token_b = _login(client, employee_b.email, b_password)
    response = client.patch(
        f"/goals/{goal_id}/key-results/{kr_id}",
        headers=_auth(token_b),
        json={"status": "completed"},
    )

    assert response.status_code == 403, response.text

    dashboard = client.get("/dashboard", headers=_auth(token_a))

    assert dashboard.status_code == 200, dashboard.text
    dashboard_goal = _find_goal_in_dashboard(dashboard.json(), "Reduce support tickets")
    assert dashboard_goal is not None, dashboard.text
    assert dashboard_goal.get("status") == "closed"
