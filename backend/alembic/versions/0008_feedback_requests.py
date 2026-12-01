"""create feedback_requests table

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_requests",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "requester_id",
            sa.String(length=36),
            sa.ForeignKey("employees.id"),
            nullable=False,
        ),
        sa.Column(
            "recipient_id",
            sa.String(length=36),
            sa.ForeignKey("employees.id"),
            nullable=False,
        ),
        sa.Column("message", sa.String(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("response_content", sa.String(), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_feedback_requests_requester_id", "feedback_requests", ["requester_id"], unique=False
    )
    op.create_index(
        "ix_feedback_requests_recipient_id", "feedback_requests", ["recipient_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_feedback_requests_recipient_id", table_name="feedback_requests")
    op.drop_index("ix_feedback_requests_requester_id", table_name="feedback_requests")
    op.drop_table("feedback_requests")
