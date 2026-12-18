"""Add appointment_date, appointment_time, description, rejection_reason, and reschedule columns.

Revision ID: 0007_appointment_workflow
Revises: 0006_monitoring_and_escalation
Create Date: 2026-12-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007_appointment_workflow"
down_revision = "0006_monitoring_and_escalation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("appointments") as batch_op:
        batch_op.add_column(sa.Column("appointment_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("appointment_time", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("rejection_reason", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("proposed_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("proposed_time", sa.String(length=16), nullable=True))
        batch_op.create_index("ix_appointments_appointment_date", ["appointment_date"])


def downgrade() -> None:
    with op.batch_alter_table("appointments") as batch_op:
        batch_op.drop_index("ix_appointments_appointment_date")
        batch_op.drop_column("proposed_time")
        batch_op.drop_column("proposed_date")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("description")
        batch_op.drop_column("appointment_time")
        batch_op.drop_column("appointment_date")
