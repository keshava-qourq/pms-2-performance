"""SQLAlchemy models.

Schema changes flow only through Alembic migrations (see backend/alembic/); this
module declares the mapped classes that migrations and the ORM both work from.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, func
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


__all__ = ["Base", "CsvImportJob", "Employee"]
