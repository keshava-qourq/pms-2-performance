"""Unit tests for the goals logic (AC-016 to AC-019).

These exercise `app.services.create_goal`, `app.services.update_key_result`,
`app.services.submit_goal` and their request schemas directly against the
database session, rather than the full integration surface (owned by
backend/tests/integration/, not this file).
"""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.errors import GOAL_NOT_FOUND, GOAL_NOT_OWNED, KEY_RESULT_NOT_FOUND
from app.models import Employee, Goal
from app.schemas import (
    GoalCreate,
    GoalOut,
    GoalSubmitRequest,
    KeyResultCreate,
    KeyResultUpdate,
)
from app.security import hash_password
from app.services import create_goal, submit_goal, update_key_result


def _make_employee(db: Session, *, email: str = "owner@example.com") -> Employee:
    employee = Employee(
        name="Goal Owner",
        email=email,
        role="employee",
        status="active",
        password_hash=hash_password("correct-horse-battery"),
    )
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


def test_ac016_creating_a_goal_saves_it_with_its_key_results(db: Session) -> None:
    employee = _make_employee(db)
    body = GoalCreate(
        title="Ship the thing",
        description="Get it out the door",
        key_results=[
            KeyResultCreate(title="Widgets shipped", target_value=10),
            KeyResultCreate(title="Bugs fixed"),
        ],
    )

    goal = create_goal(db, employee, body)

    assert goal.id
    assert goal.employee_id == employee.id
    assert goal.title == "Ship the thing"
    assert goal.description == "Get it out the door"
    assert len(goal.key_results) == 2
    assert goal.key_results[0].title == "Widgets shipped"
    assert goal.key_results[0].target_value == 10
    assert goal.key_results[0].current_value == 0
    assert goal.key_results[1].target_value is None


def test_ac016_goal_is_owned_by_the_signed_in_employee_not_a_body_field(db: Session) -> None:
    """The employee comes from the authenticated caller, never from the
    request body: GoalCreate has no field through which an id could be
    supplied, and create_goal always attributes the goal to the caller."""
    employee = _make_employee(db)
    body = GoalCreate(title="Grow the thing", key_results=[KeyResultCreate(title="KR one")])

    goal = create_goal(db, employee, body)

    assert goal.employee_id == employee.id
    assert not hasattr(body, "employee_id")


def test_ac016_goal_is_listed_among_the_employees_goals(db: Session) -> None:
    employee = _make_employee(db)
    body = GoalCreate(title="Ship the thing", key_results=[KeyResultCreate(title="KR one")])

    create_goal(db, employee, body)

    listed = db.query(Goal).filter(Goal.employee_id == employee.id).all()
    assert len(listed) == 1
    assert listed[0].title == "Ship the thing"


def test_ac016_goal_out_serialises_the_created_goal(db: Session) -> None:
    employee = _make_employee(db)
    body = GoalCreate(title="Ship the thing", key_results=[KeyResultCreate(title="KR one")])

    goal = create_goal(db, employee, body)
    out = GoalOut.model_validate(goal)

    assert out.employee_id == employee.id
    assert out.title == "Ship the thing"
    assert out.approval_status == "draft"
    assert len(out.key_results) == 1
    assert out.key_results[0].title == "KR one"
    assert out.key_results[0].current_value == 0


def test_ac017_missing_title_is_rejected_with_the_required_field_named() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GoalCreate(key_results=[KeyResultCreate(title="KR one")])

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "title" in fields


def test_ac017_blank_title_is_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GoalCreate(title="", key_results=[KeyResultCreate(title="KR one")])

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "title" in fields


def test_ac017_no_key_results_is_rejected_with_the_required_field_named() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GoalCreate(title="Ship the thing", key_results=[])

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "key_results" in fields


def test_ac017_missing_title_and_key_results_names_both_fields() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GoalCreate(key_results=[])

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "title" in fields
    assert "key_results" in fields


def test_ac017_key_result_without_a_title_is_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GoalCreate(title="Ship the thing", key_results=[KeyResultCreate(title="")])

    fields = {err["loc"][-1] for err in exc_info.value.errors()}
    assert "title" in fields


def _make_goal(db: Session, employee: Employee) -> Goal:
    body = GoalCreate(
        title="Ship the thing",
        key_results=[
            KeyResultCreate(title="Widgets shipped", target_value=10),
            KeyResultCreate(title="Bugs fixed"),
        ],
    )
    return create_goal(db, employee, body)


def test_ac018_updating_a_key_results_value_recalculates_goal_progress(db: Session) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)
    kr_with_target = goal.key_results[0]

    updated = update_key_result(
        db, employee, goal.id, kr_with_target.id, KeyResultUpdate(current_value=5)
    )

    assert updated.key_results[0].current_value == 5
    # One key result at 50% (5/10), one with no target still at 0% (not
    # started): the goal's overall progress is their average, 25%.
    assert updated.progress == 25.0


def test_ac018_marking_a_targetless_key_result_completed_recalculates_progress(
    db: Session,
) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)
    targetless_kr = goal.key_results[1]
    assert targetless_kr.target_value is None

    updated = update_key_result(
        db, employee, goal.id, targetless_kr.id, KeyResultUpdate(status="completed")
    )

    assert updated.key_results[1].status == "completed"
    # One key result at 0% (untouched, no target), one now complete (100%):
    # the average is 50%.
    assert updated.progress == 50.0


def test_ac018_update_is_saved_and_visible_on_a_fresh_read(db: Session) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)
    kr = goal.key_results[0]

    update_key_result(db, employee, goal.id, kr.id, KeyResultUpdate(current_value=10))

    reloaded = db.get(Goal, goal.id)
    assert reloaded is not None
    assert reloaded.progress == 50.0
    assert reloaded.key_results[0].current_value == 10


def test_ac018_updating_a_key_result_on_an_unknown_goal_returns_goal_not_found(
    db: Session,
) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)
    kr = goal.key_results[0]

    with pytest.raises(HTTPException) as exc_info:
        update_key_result(
            db, employee, "not-a-real-goal-id", kr.id, KeyResultUpdate(current_value=1)
        )

    assert exc_info.value.status_code == GOAL_NOT_FOUND.status_code


def test_ac018_updating_an_unknown_key_result_returns_key_result_not_found(db: Session) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)

    with pytest.raises(HTTPException) as exc_info:
        update_key_result(
            db, employee, goal.id, "not-a-real-key-result-id", KeyResultUpdate(current_value=1)
        )

    assert exc_info.value.status_code == KEY_RESULT_NOT_FOUND.status_code


def test_ac018_updating_a_key_result_on_someone_elses_goal_is_forbidden(db: Session) -> None:
    owner = _make_employee(db)
    other = _make_employee(db, email="other@example.com")
    goal = _make_goal(db, owner)
    kr = goal.key_results[0]

    with pytest.raises(HTTPException) as exc_info:
        update_key_result(db, other, goal.id, kr.id, KeyResultUpdate(current_value=1))

    assert exc_info.value.status_code == GOAL_NOT_OWNED.status_code


def test_ac018_at_least_one_field_is_required() -> None:
    with pytest.raises(ValidationError):
        KeyResultUpdate()


def test_ac019_owner_marks_their_goal_complete(db: Session) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)

    updated = submit_goal(db, employee, goal.id, GoalSubmitRequest(status="complete"))

    assert updated.status == "complete"


def test_ac019_owner_marks_their_goal_closed_and_it_is_saved(db: Session) -> None:
    employee = _make_employee(db)
    goal = _make_goal(db, employee)

    submit_goal(db, employee, goal.id, GoalSubmitRequest(status="closed"))

    reloaded = db.get(Goal, goal.id)
    assert reloaded is not None
    assert reloaded.status == "closed"


def test_ac019_submitting_an_unknown_goal_returns_goal_not_found(db: Session) -> None:
    employee = _make_employee(db)

    with pytest.raises(HTTPException) as exc_info:
        submit_goal(db, employee, "not-a-real-goal-id", GoalSubmitRequest(status="complete"))

    assert exc_info.value.status_code == GOAL_NOT_FOUND.status_code


def test_ac019_submitting_someone_elses_goal_is_forbidden(db: Session) -> None:
    owner = _make_employee(db)
    other = _make_employee(db, email="other@example.com")
    goal = _make_goal(db, owner)

    with pytest.raises(HTTPException) as exc_info:
        submit_goal(db, other, goal.id, GoalSubmitRequest(status="complete"))

    assert exc_info.value.status_code == GOAL_NOT_OWNED.status_code


def test_ac019_invalid_status_is_rejected() -> None:
    with pytest.raises(ValidationError):
        GoalSubmitRequest(status="archived")
