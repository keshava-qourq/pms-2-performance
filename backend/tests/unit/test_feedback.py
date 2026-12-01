"""Unit tests for the POST /feedback and POST /feedback/requests logic
(AC-026, AC-027, AC-028, AC-029).

These exercise `app.services.write_feedback`, `app.services.create_feedback_request`,
`app.services.get_feedback_request_for_requester` and the request/response
schemas directly against the database session, rather than the full
integration surface (owned by backend/tests/integration/, not this file).
"""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models import Employee, Feedback, FeedbackRequest
from app.schemas import FeedbackCreate, FeedbackOut, FeedbackRequestCreate, FeedbackRequestOut
from app.security import hash_password
from app.services import (
    create_feedback_request,
    get_feedback_request_for_requester,
    write_feedback,
)


def _make_employee(db: Session, *, email: str) -> Employee:
    employee = Employee(
        name="Someone",
        email=email,
        role="employee",
        status="active",
        password_hash=hash_password("correct-horse-battery"),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def test_ac026_writing_feedback_saves_it_associated_with_the_colleague(db: Session) -> None:
    author = _make_employee(db, email="author@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackCreate(recipient_id=colleague.id, content="Great work on the launch")

    feedback = write_feedback(db, author, body)

    assert feedback.id
    assert feedback.author_id == author.id
    assert feedback.recipient_id == colleague.id
    assert feedback.content == "Great work on the launch"


def test_ac026_feedback_is_authored_by_the_signed_in_employee_not_a_body_field(
    db: Session,
) -> None:
    """The author comes from the authenticated caller, never from the
    request body: FeedbackCreate has no field through which an author id
    could be supplied."""
    author = _make_employee(db, email="author@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackCreate(recipient_id=colleague.id, content="Nice job")

    feedback = write_feedback(db, author, body)

    assert feedback.author_id == author.id
    assert not hasattr(body, "author_id")


def test_ac026_feedback_is_listed_among_the_colleagues_received_feedback(db: Session) -> None:
    author = _make_employee(db, email="author@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackCreate(recipient_id=colleague.id, content="Nice job")

    write_feedback(db, author, body)

    listed = db.query(Feedback).filter(Feedback.recipient_id == colleague.id).all()
    assert len(listed) == 1
    assert listed[0].content == "Nice job"


def test_ac026_feedback_out_serialises_the_created_feedback(db: Session) -> None:
    author = _make_employee(db, email="author@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackCreate(recipient_id=colleague.id, content="Nice job")

    feedback = write_feedback(db, author, body)
    out = FeedbackOut.model_validate(feedback)

    assert out.author_id == author.id
    assert out.recipient_id == colleague.id
    assert out.content == "Nice job"
    assert out.request_id is None


def test_ac026_rejects_feedback_for_an_unknown_colleague(db: Session) -> None:
    author = _make_employee(db, email="author@example.com")
    body = FeedbackCreate(recipient_id="11111111-1111-1111-1111-111111111111", content="Nice job")

    with pytest.raises(HTTPException) as exc_info:
        write_feedback(db, author, body)

    assert exc_info.value.status_code == 422
    assert db.query(Feedback).count() == 0


def test_ac027_missing_content_is_rejected_with_the_required_field_named() -> None:
    with pytest.raises(ValidationError) as exc_info:
        FeedbackCreate(recipient_id="11111111-1111-1111-1111-111111111111")

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "content" in fields


def test_ac027_empty_content_is_rejected(db: Session) -> None:
    with pytest.raises(ValidationError) as exc_info:
        FeedbackCreate(recipient_id="11111111-1111-1111-1111-111111111111", content="")

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "content" in fields


# ---------------------------------------------------------------------------
# AC-028: requesting feedback from a chosen colleague
# ---------------------------------------------------------------------------


def test_ac028_requesting_feedback_records_it_pending_for_the_colleague(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackRequestCreate(recipient_id=colleague.id, message="Could you share feedback?")

    request = create_feedback_request(db, requester, body)

    assert request.id
    assert request.requester_id == requester.id
    assert request.recipient_id == colleague.id
    assert request.message == "Could you share feedback?"
    assert request.status == "pending"
    assert request.response_content is None
    assert request.responded_at is None


def test_ac028_request_is_authored_by_the_signed_in_employee_not_a_body_field(
    db: Session,
) -> None:
    """The requester comes from the authenticated caller, never from the
    request body: FeedbackRequestCreate has no field through which a
    requester id could be supplied."""
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackRequestCreate(recipient_id=colleague.id)

    request = create_feedback_request(db, requester, body)

    assert request.requester_id == requester.id
    assert not hasattr(body, "requester_id")


def test_ac028_request_is_visible_to_the_recipient_as_a_pending_request(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackRequestCreate(recipient_id=colleague.id)

    create_feedback_request(db, requester, body)

    pending_for_colleague = (
        db.query(FeedbackRequest)
        .filter(FeedbackRequest.recipient_id == colleague.id, FeedbackRequest.status == "pending")
        .all()
    )
    assert len(pending_for_colleague) == 1


def test_ac028_rejects_a_request_for_an_unknown_colleague(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    body = FeedbackRequestCreate(recipient_id="11111111-1111-1111-1111-111111111111")

    with pytest.raises(HTTPException) as exc_info:
        create_feedback_request(db, requester, body)

    assert exc_info.value.status_code == 422
    assert db.query(FeedbackRequest).count() == 0


def test_ac028_feedback_request_out_serialises_the_created_request(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackRequestCreate(recipient_id=colleague.id, message="Please share feedback")

    request = create_feedback_request(db, requester, body)
    out = FeedbackRequestOut.model_validate(request)

    assert out.requester_id == requester.id
    assert out.recipient_id == colleague.id
    assert out.message == "Please share feedback"
    assert out.status == "pending"
    assert out.response_content is None
    assert out.responded_at is None


def test_ac028_missing_recipient_is_rejected_with_the_required_field_named() -> None:
    with pytest.raises(ValidationError) as exc_info:
        FeedbackRequestCreate()

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "recipient_id" in fields


# ---------------------------------------------------------------------------
# AC-029: viewing a responded-to request
# ---------------------------------------------------------------------------


def test_ac029_viewing_a_responded_request_shows_the_submitted_feedback(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    request = create_feedback_request(
        db, requester, FeedbackRequestCreate(recipient_id=colleague.id)
    )

    write_feedback(
        db,
        colleague,
        FeedbackCreate(
            recipient_id=requester.id, content="Great collaboration", request_id=request.id
        ),
    )

    fetched = get_feedback_request_for_requester(db, requester, request.id)
    assert fetched is not None
    out = FeedbackRequestOut.model_validate(fetched)
    assert out.status == "responded"
    assert out.response_content == "Great collaboration"
    assert out.responded_at is not None


def test_ac029_request_stays_pending_until_the_colleague_responds(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    request = create_feedback_request(
        db, requester, FeedbackRequestCreate(recipient_id=colleague.id)
    )

    fetched = get_feedback_request_for_requester(db, requester, request.id)

    assert fetched is not None
    assert fetched.status == "pending"
    assert fetched.response_content is None


def test_ac029_another_employees_request_is_not_returned(db: Session) -> None:
    requester = _make_employee(db, email="requester@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    someone_else = _make_employee(db, email="someone-else@example.com")
    request = create_feedback_request(
        db, requester, FeedbackRequestCreate(recipient_id=colleague.id)
    )

    fetched = get_feedback_request_for_requester(db, someone_else, request.id)

    assert fetched is None


def test_ac029_a_response_naming_an_unknown_request_id_is_not_an_error(db: Session) -> None:
    author = _make_employee(db, email="author@example.com")
    colleague = _make_employee(db, email="colleague@example.com")
    body = FeedbackCreate(
        recipient_id=colleague.id,
        content="Nice job",
        request_id="11111111-1111-1111-1111-111111111111",
    )

    feedback = write_feedback(db, author, body)

    assert feedback.content == "Nice job"
    assert db.query(FeedbackRequest).count() == 0
