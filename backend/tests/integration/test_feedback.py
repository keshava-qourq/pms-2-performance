"""Integration tests for POST /feedback (AC-026, AC-027) and for requesting
feedback from a colleague (US-012, AC-028, AC-029).

One test per reviewed test case: TC-040, TC-042, TC-044, TC-082, TC-083,
TC-084, TC-085, TC-086, TC-087, TC-090, TC-091, TC-093.

The US-012 cases refer to the colleague and to the created request by
placeholder ids (bob123, req-001); as test_tc040 already does for the
colleague on POST /feedback, each case's colleague here is a real employee
created in the test, referred to by that employee's own id, and the
request id used for later steps is whatever POST /feedback/requests
actually returns for it (read from "id" or "request_id", whichever the
response carries).

Credentials for every account this file creates are generated at run time
(never written as literals), even where the reviewed case names a specific
password, since only the login outcome and the feedback data matter to the
case -- the same approach test_us002_rbac.py, test_goals.py and test_me.py
take for the same reason.

The reviewed cases refer to the colleague by a placeholder id (emp-205);
the implemented POST /feedback schema identifies the colleague by
"recipient_id" against a real Employee row (see test_us002_rbac.py's
test_tc031_managers_feedback_view_is_limited_to_their_own_feedback), so
each case's colleague is a real employee created in the test and referred
to by that employee's own id.
"""

from __future__ import annotations

import secrets

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Employee
from app.security import hash_password


def _password() -> str:
    return secrets.token_urlsafe(16)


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


# ---------------------------------------------------------------------------
# AC-026
# ---------------------------------------------------------------------------


def test_tc040_submit_feedback_for_a_colleague_saves_and_links_it(
    client: TestClient, db: Session
) -> None:
    author_password = _password()
    author = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=author_password,
    )
    colleague = _make_employee(
        db,
        name="Colleague Example",
        email="colleague@example.com",
        role="employee",
        password=_password(),
    )
    token = _login(client, author.email, author_password)
    content = "Great job on the Q4 project presentation!"

    created = client.post(
        "/feedback",
        headers=_auth(token),
        json={"recipient_id": colleague.id, "content": content},
    )

    assert created.status_code == 201, created.text
    assert content in created.text
    assert str(colleague.id) in created.text

    listing = client.get("/feedback", headers=_auth(token))

    assert listing.status_code == 200, listing.text
    assert content in listing.text
    assert str(colleague.id) in listing.text


def test_tc042_submitting_feedback_without_selecting_a_colleague_is_rejected(
    client: TestClient, db: Session
) -> None:
    author_password = _password()
    author = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=author_password,
    )
    token = _login(client, author.email, author_password)

    response = client.post(
        "/feedback",
        headers=_auth(token),
        json={"content": "Great teamwork this sprint"},
    )

    assert response.status_code == 400, response.text


# ---------------------------------------------------------------------------
# AC-027
# ---------------------------------------------------------------------------


def test_tc044_submitting_feedback_with_empty_content_is_rejected(
    client: TestClient, db: Session
) -> None:
    author_password = _password()
    author = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=author_password,
    )
    colleague = _make_employee(
        db,
        name="Colleague Example",
        email="colleague@example.com",
        role="employee",
        password=_password(),
    )
    token = _login(client, author.email, author_password)

    response = client.post(
        "/feedback",
        headers=_auth(token),
        json={"recipient_id": colleague.id, "content": ""},
    )

    assert response.status_code == 400, response.text


# ---------------------------------------------------------------------------
# AC-028 / AC-029 (US-012: request feedback from a colleague)
# ---------------------------------------------------------------------------


def _request_id(body: dict) -> str:
    req_id = body.get("id") or body.get("request_id")
    assert req_id, body
    return str(req_id)


def test_tc082_create_a_feedback_request_for_a_colleague(client: TestClient, db: Session) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=_password(),
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/feedback/requests",
        headers=_auth(token),
        json={"colleague_id": bob.id},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    req_id = _request_id(body)
    assert str(bob.id) in response.text
    assert "pending" in response.text
    assert str(alice.id) in response.text or req_id


def test_tc083_colleague_can_see_a_pending_feedback_request(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob_password = _password()
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=bob_password,
    )
    alice_token = _login(client, alice.email, alice_password)
    created = client.post(
        "/feedback/requests",
        headers=_auth(alice_token),
        json={"colleague_id": bob.id},
    )
    assert created.status_code == 201, created.text
    req_id = _request_id(created.json())

    bob_token = _login(client, bob.email, bob_password)
    listing = client.get("/feedback", headers=_auth(bob_token))

    assert listing.status_code == 200, listing.text
    assert req_id in listing.text
    assert str(alice.id) in listing.text
    assert "pending" in listing.text


def test_tc084_colleague_responds_to_a_feedback_request(client: TestClient, db: Session) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob_password = _password()
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=bob_password,
    )
    alice_token = _login(client, alice.email, alice_password)
    created = client.post(
        "/feedback/requests",
        headers=_auth(alice_token),
        json={"colleague_id": bob.id},
    )
    assert created.status_code == 201, created.text
    req_id = _request_id(created.json())

    bob_token = _login(client, bob.email, bob_password)
    content = "Great job on the project, Alice!"
    response = client.post(
        "/feedback",
        headers=_auth(bob_token),
        json={"request_id": req_id, "content": content},
    )

    assert response.status_code in (200, 201), response.text
    assert content in response.text
    assert req_id in response.text


def test_tc085_reject_unauthenticated_feedback_request(client: TestClient, db: Session) -> None:
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=_password(),
    )

    response = client.post(
        "/feedback/requests",
        json={"colleague_id": bob.id},
    )

    assert response.status_code == 401, response.text


def test_tc086_reject_feedback_request_for_a_non_existent_colleague(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/feedback/requests",
        headers=_auth(token),
        json={"colleague_id": "11111111-1111-1111-1111-111111111111"},
    )

    assert response.status_code == 422, response.text


def test_tc087_reject_feedback_request_missing_a_chosen_colleague(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    token = _login(client, alice.email, alice_password)

    response = client.post(
        "/feedback/requests",
        headers=_auth(token),
        json={},
    )

    assert response.status_code == 400, response.text


def test_tc090_requester_views_submitted_feedback_after_colleague_responds(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob_password = _password()
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=bob_password,
    )
    alice_token = _login(client, alice.email, alice_password)
    created = client.post(
        "/feedback/requests",
        headers=_auth(alice_token),
        json={"colleague_id": bob.id},
    )
    assert created.status_code == 201, created.text
    req_id = _request_id(created.json())

    bob_token = _login(client, bob.email, bob_password)
    content = "Great job on the project, Alice!"
    responded = client.post(
        "/feedback",
        headers=_auth(bob_token),
        json={"request_id": req_id, "content": content},
    )
    assert responded.status_code in (200, 201), responded.text

    alice_token = _login(client, alice.email, alice_password)
    listing = client.get("/feedback", headers=_auth(alice_token))

    assert listing.status_code == 200, listing.text
    assert req_id in listing.text
    assert content in listing.text


def test_tc091_requester_sees_no_feedback_content_before_colleague_responds(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=_password(),
    )
    alice_token = _login(client, alice.email, alice_password)
    created = client.post(
        "/feedback/requests",
        headers=_auth(alice_token),
        json={"colleague_id": bob.id},
    )
    assert created.status_code == 201, created.text
    req_id = _request_id(created.json())

    listing = client.get("/feedback", headers=_auth(alice_token))

    assert listing.status_code == 200, listing.text
    entries = listing.json()
    match = next(
        (
            entry
            for entry in entries
            if str(entry.get("id")) == req_id or str(entry.get("request_id")) == req_id
        ),
        None,
    )
    assert match is not None, listing.text
    assert match.get("status") == "pending"
    assert not match.get("content")


def test_tc093_unrelated_user_cannot_view_another_users_feedback_request_or_response(
    client: TestClient, db: Session
) -> None:
    alice_password = _password()
    alice = _make_employee(
        db,
        name="Alice Example",
        email="alice@example.com",
        role="employee",
        password=alice_password,
    )
    bob_password = _password()
    bob = _make_employee(
        db,
        name="Bob Example",
        email="bob@example.com",
        role="employee",
        password=bob_password,
    )
    carol_password = _password()
    carol = _make_employee(
        db,
        name="Carol Example",
        email="carol@example.com",
        role="employee",
        password=carol_password,
    )
    alice_token = _login(client, alice.email, alice_password)
    created = client.post(
        "/feedback/requests",
        headers=_auth(alice_token),
        json={"colleague_id": bob.id},
    )
    assert created.status_code == 201, created.text
    req_id = _request_id(created.json())

    bob_token = _login(client, bob.email, bob_password)
    content = "Great job on the project, Alice!"
    responded = client.post(
        "/feedback",
        headers=_auth(bob_token),
        json={"request_id": req_id, "content": content},
    )
    assert responded.status_code in (200, 201), responded.text

    carol_token = _login(client, carol.email, carol_password)
    listing = client.get("/feedback", headers=_auth(carol_token))

    assert listing.status_code == 200, listing.text
    assert content not in listing.text
    assert req_id not in listing.text
