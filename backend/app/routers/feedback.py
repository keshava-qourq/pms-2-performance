"""Feedback: writing it, requesting it, and listing given/received.

POST /feedback (AC-026, AC-027) and POST /feedback/requests (AC-028,
AC-029) are this story's endpoints; the latter is declared here as a stub
until its logic is implemented. GET /feedback is scaffolded from the
approved architecture for a later story and stays a stub until that is
built.
"""

from typing import Literal

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import FEEDBACK_RECIPIENT_NOT_FOUND
from app.models import Employee
from app.schemas import (
    FeedbackCreate,
    FeedbackOut,
    FeedbackRequestCreate,
    FeedbackRequestOut,
    StubResponse,
)
from app.security import get_current_employee
from app.services import create_feedback_request
from app.services import write_feedback as save_feedback

router = APIRouter(tags=["feedback"])

_WRITE_RESPONSES = {
    **FEEDBACK_RECIPIENT_NOT_FOUND.openapi_response(),
}


@router.post(
    "/feedback",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
    responses=_WRITE_RESPONSES,
)
async def write_feedback(
    body: FeedbackCreate,
    current: Employee = Depends(get_current_employee),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> FeedbackOut:
    """AC-026: save the feedback, associated with the chosen colleague and
    authored by the signed-in employee -- never by an id the request body
    could supply. AC-027 (empty content) is already rejected by
    ``FeedbackCreate`` before this body runs, with a 422 naming the field."""
    feedback = save_feedback(db, current, body)
    return FeedbackOut.model_validate(feedback)


_REQUEST_RESPONSES = {
    **FEEDBACK_RECIPIENT_NOT_FOUND.openapi_response(),
}


@router.post(
    "/feedback/requests",
    response_model=FeedbackRequestOut,
    status_code=status.HTTP_201_CREATED,
    responses=_REQUEST_RESPONSES,
)
async def request_feedback(
    body: FeedbackRequestCreate,
    current: Employee = Depends(get_current_employee),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> FeedbackRequestOut:
    """AC-028: record a request for feedback from a chosen colleague, so the
    colleague can see and respond to it; the requester is always the
    signed-in caller, never an id this body could supply. AC-029: once the
    colleague responds, the request (fetched by its requester) carries their
    submitted feedback."""
    request = create_feedback_request(db, current, body)
    return FeedbackRequestOut.model_validate(request)


@router.get("/feedback", response_model=StubResponse)
async def list_feedback(direction: Literal["received", "given"] | None = None) -> StubResponse:
    return StubResponse(endpoint="GET /feedback")
