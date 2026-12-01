"""Pydantic request and response models.

One pair per entity in the approved data model, plus the placeholder every
generated route returns until it has been implemented.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserSummary(BaseModel):
    id: str
    name: str
    email: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class ManagerSummary(BaseModel):
    id: str
    name: str
    email: str
    role: str


class MeResponse(BaseModel):
    id: str
    name: str
    email: str
    role: str
    status: str
    created_at: datetime
    updated_at: datetime
    manager: ManagerSummary | None = None


EmployeeRole = Literal["employee", "manager", "hr_admin"]
EmployeeStatus = Literal["active", "inactive"]


class EmployeeCreate(BaseModel):
    """Only the fields performance management needs (NFR-003): no address,
    DOB, salary or demographic data, and no other field is accepted."""

    model_config = ConfigDict(extra="forbid")

    name: str
    email: EmailStr
    role: EmployeeRole
    manager_id: str | None = None


class EmployeeUpdate(BaseModel):
    """Any subset of the minimised fields; anything else is rejected."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    email: EmailStr | None = None
    role: EmployeeRole | None = None
    manager_id: str | None = None
    status: EmployeeStatus | None = None


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str
    manager_id: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class EmployeeListResponse(BaseModel):
    items: list[EmployeeOut]
    total: int
    page: int
    page_size: int


CsvImportJobStatus = Literal["queued", "processing", "completed", "failed"]


class CsvImportRowError(BaseModel):
    """Why one row of an uploaded CSV was rejected (AC-013, NFR-009)."""

    row_number: int
    email: str | None = None
    errors: list[str]


class CsvImportJobOut(BaseModel):
    """A bulk import job's progress and outcome (AC-012, AC-013, AC-014,
    NFR-006): queued for background processing, then polled by job id for a
    summary of rows created, rows updated and rows rejected, each with why."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    status: CsvImportJobStatus
    total_rows: int | None = None
    created_count: int = 0
    updated_count: int = 0
    failed_count: int = 0
    row_errors: list[CsvImportRowError] = []
    created_at: datetime
    updated_at: datetime


KeyResultStatus = Literal["not_started", "in_progress", "completed"]


class KeyResultCreate(BaseModel):
    """One key result given when an objective is created (AC-016, AC-017):
    a title is required, a target value is optional (some key results are
    tracked by status alone)."""

    model_config = ConfigDict(extra="forbid")

    title: str
    target_value: float | None = None

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value


class GoalCreate(BaseModel):
    """POST /goals (AC-016): an objective is always owned by the signed-in
    caller, never by an id this body could supply. AC-017: a title and at
    least one key result are both required."""

    model_config = ConfigDict(extra="forbid")

    title: str
    description: str | None = None
    key_results: list[KeyResultCreate]

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value

    @field_validator("key_results")
    @classmethod
    def _at_least_one_key_result(cls, value: list[KeyResultCreate]) -> list[KeyResultCreate]:
        if not value:
            raise ValueError("At least one key result is required")
        return value


class KeyResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    target_value: float | None
    current_value: float
    status: KeyResultStatus


class GoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    employee_id: str
    title: str
    description: str | None
    status: str
    progress: float
    approval_status: str
    created_at: datetime
    key_results: list[KeyResultOut]


# The two outcomes AC-019 lets a goal's owner mark it with through POST
# /goals/{id}/submit. "active" (the default) and "draft"/"submitted" states
# belong to goal creation and manager-review flows this story does not
# touch.
GoalCompletionStatus = Literal["complete", "closed"]


class KeyResultUpdate(BaseModel):
    """PATCH /goals/{id}/key-results/{kr_id} (AC-018): update a key result's
    progress value, its status, or both. At least one must be given."""

    model_config = ConfigDict(extra="forbid")

    current_value: float | None = None
    status: KeyResultStatus | None = None

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "KeyResultUpdate":
        if self.current_value is None and self.status is None:
            raise ValueError("Provide current_value, status, or both")
        return self


class GoalSubmitRequest(BaseModel):
    """POST /goals/{id}/submit (AC-019): the goal's owner marks it complete
    or closed, so the change is reflected on their dashboard."""

    model_config = ConfigDict(extra="forbid")

    status: GoalCompletionStatus


GoalReviewDecision = Literal["approved", "rejected"]


class GoalReviewRequest(BaseModel):
    """POST /goals/{id}/review: a manager's decision on a submitted goal.
    Scaffolded for the manager-review story; not implemented by this one."""

    model_config = ConfigDict(extra="forbid")

    decision: GoalReviewDecision
    comment: str | None = None


FeedbackRequestStatus = Literal["pending", "responded"]


class FeedbackRequestCreate(BaseModel):
    """POST /feedback/requests (AC-028): ask a chosen colleague for
    feedback. The requester is always the signed-in caller, never an id
    this body could supply."""

    model_config = ConfigDict(extra="forbid")

    recipient_id: str
    message: str | None = None


class FeedbackRequestOut(BaseModel):
    """A recorded feedback request (AC-028), and -- once the colleague has
    responded -- the feedback they submitted against it (AC-029)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    requester_id: str
    recipient_id: str
    message: str | None
    status: FeedbackRequestStatus
    response_content: str | None = None
    responded_at: datetime | None = None
    created_at: datetime


class StubResponse(BaseModel):
    """What a generated route returns until someone implements it.

    A stub that returns a typed body rather than raising keeps the service
    startable and its OpenAPI document complete, so the frontend can be built
    against the agreed shape while the handlers are still being written.
    """

    endpoint: str
    status: str = "not_implemented"
    detail: str = "Scaffolded from the approved API spec; no behaviour yet."
