"""Initial MediGraph AI database schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-15
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "patients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("external_code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("age", sa.Float(), nullable=False),
        sa.Column("sex", sa.Integer(), nullable=False),
        sa.Column("smoking_status", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("family_history_cvd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("family_history_diabetes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pregnancies", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patients_external_code", "patients", ["external_code"], unique=True)

    op.create_table(
        "visits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("visit_date", sa.Date(), nullable=False),
        sa.Column("bmi", sa.Float(), nullable=True),
        sa.Column("systolic_bp", sa.Float(), nullable=True),
        sa.Column("diastolic_bp", sa.Float(), nullable=True),
        sa.Column("heart_rate", sa.Float(), nullable=True),
        sa.Column("fasting_glucose", sa.Float(), nullable=True),
        sa.Column("hba1c", sa.Float(), nullable=True),
        sa.Column("total_cholesterol", sa.Float(), nullable=True),
        sa.Column("ldl_cholesterol", sa.Float(), nullable=True),
        sa.Column("hdl_cholesterol", sa.Float(), nullable=True),
        sa.Column("triglycerides", sa.Float(), nullable=True),
        sa.Column("creatinine", sa.Float(), nullable=True),
        sa.Column("insulin", sa.Float(), nullable=True),
        sa.Column("chest_pain_type", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("exercise_angina", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("st_depression", sa.Float(), nullable=False, server_default="0"),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("reliability_score", sa.Float(), nullable=False, server_default="100"),
        sa.Column("digital_twin_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_visits_patient_id", "visits", ["patient_id"])
    op.create_index("ix_visits_visit_date", "visits", ["visit_date"])

    op.create_table(
        "prediction_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "visit_id",
            sa.Integer(),
            sa.ForeignKey("visits.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("clinician_email", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=48), nullable=False),
        sa.Column("overall_risk_tier", sa.String(length=24), nullable=True),
        sa.Column("cvd_probability", sa.Float(), nullable=True),
        sa.Column("diabetes_probability", sa.Float(), nullable=True),
        sa.Column("reliability_score", sa.Float(), nullable=False),
        sa.Column("is_ood", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "early_warning_triggered",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "is_what_if_simulation",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("input_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("explanation_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_prediction_audits_patient_id", "prediction_audits", ["patient_id"])

    op.create_table(
        "clinician_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "audit_id",
            sa.Integer(),
            sa.ForeignKey("prediction_audits.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("clinician_email", sa.String(length=255), nullable=False),
        sa.Column("agreement", sa.String(length=32), nullable=False),
        sa.Column("clinical_notes", sa.Text(), nullable=True),
        sa.Column("observed_outcome", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clinician_feedback_audit_id", "clinician_feedback", ["audit_id"])


def downgrade() -> None:
    op.drop_table("clinician_feedback")
    op.drop_table("prediction_audits")
    op.drop_table("visits")
    op.drop_table("patients")
    op.drop_table("users")
