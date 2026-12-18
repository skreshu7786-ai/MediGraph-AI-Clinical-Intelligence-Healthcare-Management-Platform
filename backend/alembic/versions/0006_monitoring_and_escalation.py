"""Add real-time vital_telemetry, monitoring_thresholds, and alert escalation columns.

Revision ID: 0006_monitoring_and_escalation
Revises: 0005_lab_extractions
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0006_monitoring_and_escalation"
down_revision = "0005_lab_extractions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vital_telemetry",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recorded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("device_id", sa.String(length=80), nullable=True),
        sa.Column("device_model", sa.String(length=120), nullable=True),
        sa.Column("heart_rate", sa.Float(), nullable=True),
        sa.Column("systolic_bp", sa.Float(), nullable=True),
        sa.Column("diastolic_bp", sa.Float(), nullable=True),
        sa.Column("oxygen_saturation", sa.Float(), nullable=True),
        sa.Column("body_temperature", sa.Float(), nullable=True),
        sa.Column("blood_glucose", sa.Float(), nullable=True),
        sa.Column("is_abnormal", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("abnormal_flags_json", sa.JSON(), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_vital_telemetry_patient_id", "vital_telemetry", ["patient_id"])
    op.create_index("ix_vital_telemetry_source_type", "vital_telemetry", ["source_type"])
    op.create_index("ix_vital_telemetry_measured_at", "vital_telemetry", ["measured_at"])

    op.create_table(
        "monitoring_thresholds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("hr_min", sa.Float(), nullable=False, server_default="50.0"),
        sa.Column("hr_max", sa.Float(), nullable=False, server_default="115.0"),
        sa.Column("sbp_min", sa.Float(), nullable=False, server_default="85.0"),
        sa.Column("sbp_max", sa.Float(), nullable=False, server_default="160.0"),
        sa.Column("dbp_max", sa.Float(), nullable=False, server_default="100.0"),
        sa.Column("spo2_min", sa.Float(), nullable=False, server_default="92.0"),
        sa.Column("temp_min", sa.Float(), nullable=False, server_default="35.5"),
        sa.Column("temp_max", sa.Float(), nullable=False, server_default="38.3"),
        sa.Column("glucose_min", sa.Float(), nullable=False, server_default="65.0"),
        sa.Column("glucose_max", sa.Float(), nullable=False, server_default="220.0"),
        sa.Column("reviewed_by_email", sa.String(length=255), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_monitoring_thresholds_patient_id",
        "monitoring_thresholds",
        ["patient_id"],
        unique=True,
    )

    with op.batch_alter_table("clinical_alerts") as batch_op:
        batch_op.add_column(
            sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("clinical_alerts") as batch_op:
        batch_op.drop_column("escalated_at")
        batch_op.drop_column("escalation_level")

    op.drop_index("ix_monitoring_thresholds_patient_id", table_name="monitoring_thresholds")
    op.drop_table("monitoring_thresholds")
    op.drop_index("ix_vital_telemetry_measured_at", table_name="vital_telemetry")
    op.drop_index("ix_vital_telemetry_source_type", table_name="vital_telemetry")
    op.drop_index("ix_vital_telemetry_patient_id", table_name="vital_telemetry")
    op.drop_table("vital_telemetry")
