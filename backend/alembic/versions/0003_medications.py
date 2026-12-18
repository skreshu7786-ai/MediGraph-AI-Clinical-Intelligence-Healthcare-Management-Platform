"""Add medications / prescriptions table with allergy cross-check metadata.

Revision ID: 0003_medications
Revises: 0002_enterprise_clinical
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_medications"
down_revision = "0002_enterprise_clinical"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "medications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "visit_id",
            sa.Integer(),
            sa.ForeignKey("visits.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "prescribed_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("prescribed_by_email", sa.String(length=255), nullable=False),
        sa.Column("medication_name", sa.String(length=160), nullable=False),
        sa.Column("generic_name", sa.String(length=160), nullable=True),
        sa.Column("rxnorm_code", sa.String(length=32), nullable=True),
        sa.Column("dosage", sa.String(length=80), nullable=False),
        sa.Column("frequency", sa.String(length=80), nullable=False),
        sa.Column("route", sa.String(length=48), nullable=False, server_default="oral"),
        sa.Column("indication", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("allergy_warning", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_medications_patient_id", "medications", ["patient_id"])
    op.create_index("ix_medications_status", "medications", ["status"])


def downgrade() -> None:
    op.drop_index("ix_medications_status", table_name="medications")
    op.drop_index("ix_medications_patient_id", table_name="medications")
    op.drop_table("medications")
