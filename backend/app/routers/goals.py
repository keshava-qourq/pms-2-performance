"""Goal creation, key result updates, submission and manager review.

POST /goals is this story's endpoint (AC-016, AC-017). The other three routes
are scaffolded from the approved architecture for later stories and stay
stubs until those are built.
"""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import GOAL_NOT_FOUND, GOAL_NOT_OWNED, KEY_RESULT_NOT_FOUND
from app.models import Employee
from app.schemas import (
    GoalCreate,
    GoalOut,
    GoalReviewRequest,
    GoalSubmitRequest,
    KeyResultUpdate,
    StubResponse,
)
from app.security import get_current_employee
from app.services import create_goal as create_goal_record
from app.services import submit_goal as submit_goal_record
from app.services import update_key_result as update_key_result_record

router = APIRouter(tags=["goals"])

_KEY_RESULT_UPDATE_RESPONSES = {
    **GOAL_NOT_FOUND.openapi_response(),
    **KEY_RESULT_NOT_FOUND.openapi_response(),
    **GOAL_NOT_OWNED.openapi_response(),
}

_GOAL_SUBMIT_RESPONSES = {
    **GOAL_NOT_FOUND.openapi_response(),
    **GOAL_NOT_OWNED.openapi_response(),
}


@router.post("/goals", response_model=GoalOut, status_code=status.HTTP_201_CREATED)
def create_goal(
    body: GoalCreate,
    current: Employee = Depends(get_current_employee),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GoalOut:
    """AC-016: save the objective and its key results, owned by the
    signed-in employee -- never by an id the request body could supply.
    AC-017 (missing title / no key results) is already rejected by
    ``GoalCreate`` before this body runs, with a 422 naming the field(s)."""
    goal = create_goal_record(db, current, body)
    return GoalOut.model_validate(goal)


@router.patch(
    "/goals/{goal_id}/key-results/{key_result_id}",
    response_model=GoalOut,
    responses=_KEY_RESULT_UPDATE_RESPONSES,
)
def update_key_result(
    goal_id: uuid.UUID,
    key_result_id: uuid.UUID,
    body: KeyResultUpdate,
    current: Employee = Depends(get_current_employee),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GoalOut:
    """AC-018: update a key result's progress value or status and
    recalculate the parent goal's overall progress."""
    goal = update_key_result_record(db, current, str(goal_id), str(key_result_id), body)
    return GoalOut.model_validate(goal)


@router.post(
    "/goals/{goal_id}/submit",
    response_model=GoalOut,
    responses=_GOAL_SUBMIT_RESPONSES,
)
def submit_goal(
    goal_id: uuid.UUID,
    body: GoalSubmitRequest,
    current: Employee = Depends(get_current_employee),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
) -> GoalOut:
    """AC-019: the goal's owner marks it complete or closed, reflected on
    their dashboard."""
    goal = submit_goal_record(db, current, str(goal_id), body)
    return GoalOut.model_validate(goal)


@router.post("/goals/{goal_id}/review", response_model=StubResponse)
async def review_goal(goal_id: uuid.UUID, body: GoalReviewRequest) -> StubResponse:
    return StubResponse(endpoint="POST /goals/{id}/review")
