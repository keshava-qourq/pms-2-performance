"""SQLAlchemy models.

Schema changes flow only through Alembic migrations (see backend/alembic/); this
module declares the mapped classes that migrations and the ORM both work from.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Employee(Base):
    """A member of the single organisation this system serves (NFR-007).

    Fields are limited to what performance management needs: identity,
    reporting line, status and the password hash used to authenticate --
    nothing beyond that (NFR-003).
    """

    __tablename__ = "employees"
    __table_args__ = (
        Index("ix_employees_email", "email", unique=True),
        Index("ix_employees_manager_id", "manager_id"),
        Index("ix_employees_name", "name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    manager_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("employees.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # Set when a GDPR erasure request has been actioned for this employee
    # (AC-037, AC-038); ``None`` otherwise.
    erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    manager: Mapped["Employee | None"] = relationship(
        "Employee", remote_side=[id], foreign_keys=[manager_id]
    )


class Goal(Base):
    """An objective an employee owns, tracked through a set of key results
    (US-007, US-008; AC-016 to AC-019).

    ``status`` records the owner's own completion marker ("active",
    "complete" or "closed" -- AC-019); ``approval_status`` separately tracks
    whether a manager has reviewed it ("draft", "submitted", "approved",
    "rejected"), a different axis the manager-review story owns.
    ``progress`` is the recalculated overall percentage (AC-018), derived
    from the owned key results rather than set directly by a caller.
    """

    __tablename__ = "goals"
    __table_args__ = (Index("ix_goals_employee_id", "employee_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    employee_id: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    progress: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    approval_status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    key_results: Mapped[list["KeyResult"]] = relationship(
        "KeyResult",
        back_populates="goal",
        cascade="all, delete-orphan",
        order_by="KeyResult.id",
    )


class KeyResult(Base):
    """A measurable result that contributes to its goal's overall progress
    (US-007, US-008; AC-016, AC-018)."""

    __tablename__ = "key_results"
    __table_args__ = (Index("ix_key_results_goal_id", "goal_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    goal_id: Mapped[str] = mapped_column(String(36), ForeignKey("goals.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    target_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_value: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_started")

    goal: Mapped["Goal"] = relationship("Goal", back_populates="key_results")


class Feedback(Base):
    """Feedback one employee writes about a colleague (US-004; AC-026,
    AC-027)."""

    __tablename__ = "feedback"
    __table_args__ = (
        Index("ix_feedback_author_id", "author_id"),
        Index("ix_feedback_recipient_id", "recipient_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    author_id: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=False)
    recipient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id"), nullable=False
    )
    request_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    content: Mapped[str] = mapped_column(String(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FeedbackRequest(Base):
    """A request that one employee asks a chosen colleague for feedback
    (US-012; AC-028), and -- once the colleague has responded by writing
    feedback that names this request -- the response linked to it (AC-029).

    ``status`` starts ``"pending"`` and becomes ``"responded"`` the moment a
    ``Feedback`` row is written with this request's id (see
    ``app.services.write_feedback``), which also copies the feedback's
    content and timestamp here so the requester can see both in one read.
    """

    __tablename__ = "feedback_requests"
    __table_args__ = (
        Index("ix_feedback_requests_requester_id", "requester_id"),
        Index("ix_feedback_requests_recipient_id", "recipient_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    requester_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id"), nullable=False
    )
    recipient_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id"), nullable=False
    )
    message: Mapped[str | None] = mapped_column(String(), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    response_content: Mapped[str | None] = mapped_column(String(), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Consent(Base):
    """An employee's own consent status for a given data-processing purpose
    (US-006; AC-040). One row per ``(employee_id, purpose)``."""

    __tablename__ = "consents"
    __table_args__ = (
        Index("ix_consents_employee_id", "employee_id"),
        Index("ix_consents_employee_purpose", "employee_id", "purpose", unique=True),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    employee_id: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AuditLog(Base):
    """Durable evidence that an action was taken, by whom and when -- kept
    even once the personal data it concerns is no longer accessible (US-006;
    AC-038)."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_actor_id", "actor_id"),
        Index("ix_audit_logs_target_id", "target_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    target_type: Mapped[str] = mapped_column(String(50), nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CsvImportJob(Base):
    """A bulk employee CSV upload queued for background processing (US-005;
    AC-012, AC-013, AC-014, NFR-006, NFR-009).

    ``file_key`` names where the uploaded bytes are stored (see
    app/storage.py); the queue message only carries the job id (see
    app.queue.CsvImportJobMessage), so the worker reads the file back by this
    key rather than carrying it through the queue itself. ``row_errors`` is
    the per-row reason a row did not import, kept alongside the success
    counts so a failed row is visible without ever having touched a valid
    one's data.
    """

    __tablename__ = "csv_import_jobs"
    __table_args__ = (Index("ix_csv_import_jobs_uploaded_by", "uploaded_by"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    uploaded_by: Mapped[str] = mapped_column(String(36), ForeignKey("employees.id"), nullable=False)
    file_key: Mapped[str] = mapped_column(String(255), nullable=False)
    total_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_errors: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


__all__ = [
    "AuditLog",
    "Base",
    "Consent",
    "CsvImportJob",
    "Employee",
    "Feedback",
    "FeedbackRequest",
    "Goal",
    "KeyResult",
]
