"""Add lab_extractions table for OCR/parsed lab verification workflow.

Revision ID: 0005_lab_extractions
Revises: 0004_communications
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005_lab_extractions"
down_revision = "0004_communications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "lab_extractions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("patient_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.Column("extraction_engine", sa.String(length=64), nullable=False),
        sa.Column("ocr_available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("extracted_values_json", sa.JSON(), nullable=False),
        sa.Column("reference_flags_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_review"),
        sa.Column(
            "verified_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verified_by_email", sa.String(length=255), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_lab_extractions_document_id", "lab_extractions", ["document_id"])
    op.create_index("ix_lab_extractions_patient_id", "lab_extractions", ["patient_id"])
    op.create_index("ix_lab_extractions_status", "lab_extractions", ["status"])


def downgrade() -> None:
    op.drop_index("ix_lab_extractions_status", table_name="lab_extractions")
    op.drop_index("ix_lab_extractions_patient_id", table_name="lab_extractions")
    op.drop_index("ix_lab_extractions_document_id", table_name="lab_extractions")
    op.drop_table("lab_extractions")
