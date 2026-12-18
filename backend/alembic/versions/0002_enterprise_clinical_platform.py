"""Enterprise Clinical Platform schema expansion.

Revision ID: 0002_enterprise_clinical
Revises: 0001_initial_schema
Create Date: 2026-12-16
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_enterprise_clinical"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Organizations & Clinics
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("org_type", sa.String(length=48), nullable=False, server_default="hospital"),
        sa.Column("country", sa.String(length=64), nullable=False, server_default="IN"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_organizations_code", "organizations", ["code"], unique=True)

    op.create_table(
        "clinics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clinics_organization_id", "clinics", ["organization_id"])
    op.create_index("ix_clinics_code", "clinics", ["code"], unique=True)

    # 2. Roles & Permissions
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=32), nullable=False, unique=True),
        sa.Column("description", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("description", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_permissions_code", "permissions", ["code"], unique=True)

    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )
    op.create_index("ix_role_permissions_role_id", "role_permissions", ["role_id"])
    op.create_index("ix_role_permissions_permission_id", "role_permissions", ["permission_id"])

    # 3. Extend users
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("role_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("organization_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("clinic_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            )
        )
        batch_op.create_index("ix_users_role", ["role"])
        batch_op.create_index("ix_users_organization_id", ["organization_id"])

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("jti", sa.String(length=64), nullable=False, unique=True),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_jti", "user_sessions", ["jti"], unique=True)
    op.create_index(
        "ix_user_sessions_refresh_token_hash",
        "user_sessions",
        ["refresh_token_hash"],
        unique=True,
    )

    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_login_attempts_email", "login_attempts", ["email"])

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_index(
        "ix_password_reset_tokens_token_hash",
        "password_reset_tokens",
        ["token_hash"],
        unique=True,
    )

    # 4. Extend patients & clinical sub-tables
    with op.batch_alter_table("patients") as batch_op:
        batch_op.add_column(sa.Column("mrn", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("date_of_birth", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("phone", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("email", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("address", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("emergency_contact_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("emergency_contact_phone", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("organization_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("clinic_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("assigned_doctor_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("patient_user_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("consent_status", sa.String(length=32), nullable=False, server_default="granted")
        )
        batch_op.add_column(
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("deactivation_reason", sa.Text(), nullable=True))
        batch_op.create_index("ix_patients_mrn", ["mrn"])
        batch_op.create_index("ix_patients_organization_id", ["organization_id"])
        batch_op.create_index("ix_patients_assigned_doctor_id", ["assigned_doctor_id"])
        batch_op.create_index("ix_patients_patient_user_id", ["patient_user_id"])
        batch_op.create_index("ix_patients_is_active", ["is_active"])

    op.create_table(
        "patient_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assigned_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patient_assignments_patient_id", "patient_assignments", ["patient_id"])
    op.create_index("ix_patient_assignments_doctor_id", "patient_assignments", ["doctor_id"])

    op.create_table(
        "medical_conditions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("condition_name", sa.String(length=160), nullable=False),
        sa.Column("icd10_code", sa.String(length=32), nullable=True),
        sa.Column("snomed_code", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("diagnosed_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "recorded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_medical_conditions_patient_id", "medical_conditions", ["patient_id"])

    op.create_table(
        "allergies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("allergen", sa.String(length=160), nullable=False),
        sa.Column("reaction", sa.String(length=255), nullable=True),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="moderate"),
        sa.Column(
            "recorded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_allergies_patient_id", "allergies", ["patient_id"])

    op.create_table(
        "consent_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("patients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("consent_type", sa.String(length=64), nullable=False, server_default="clinical_care"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="granted"),
        sa.Column(
            "communication_preference",
            sa.String(length=32),
            nullable=False,
            server_default="portal_only",
        ),
        sa.Column(
            "recorded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_consent_records_patient_id", "consent_records", ["patient_id"])

    # 5. Extend visits & add visit_revisions
    with op.batch_alter_table("visits") as batch_op:
        batch_op.add_column(sa.Column("doctor_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("height_cm", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("weight_kg", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("respiratory_rate", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("body_temperature", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("oxygen_saturation", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("symptoms", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("clinician_diagnosis", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_visits_doctor_id", ["doctor_id"])

    op.create_table(
        "visit_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "visit_id",
            sa.Integer(),
            sa.ForeignKey("visits.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "editor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("editor_email", sa.String(length=255), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.Column("previous_values_json", sa.JSON(), nullable=False),
        sa.Column("new_values_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_visit_revisions_visit_id", "visit_revisions", ["visit_id"])

    # 6. Extend prediction_audits & clinician_feedback, add audit_events
    with op.batch_alter_table("prediction_audits") as batch_op:
        batch_op.add_column(
            sa.Column(
                "model_name",
                sa.String(length=120),
                nullable=False,
                server_default="MediGraph Dual-Risk XGBoost",
            )
        )
        batch_op.add_column(
            sa.Column(
                "model_version",
                sa.String(length=64),
                nullable=False,
                server_default="cardiovascular-xgb-v1.0|diabetes-xgb-v1.0",
            )
        )
        batch_op.add_column(
            sa.Column(
                "data_quality_status",
                sa.String(length=32),
                nullable=False,
                server_default="high",
            )
        )
        batch_op.add_column(
            sa.Column("review_status", sa.String(length=32), nullable=False, server_default="pending")
        )
        batch_op.add_column(
            sa.Column("limitations_json", sa.JSON(), nullable=False, server_default="[]")
        )

    with op.batch_alter_table("clinician_feedback") as batch_op:
        batch_op.add_column(sa.Column("follow_up_decision", sa.Text(), nullable=True))

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("user_email", sa.String(length=255), nullable=True),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("patient_id", sa.Integer(), nullable=True),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=False),
        sa.Column("event_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_user_id", "audit_events", ["user_id"])
    op.create_index("ix_audit_events_user_email", "audit_events", ["user_email"])
    op.create_index("ix_audit_events_organization_id", "audit_events", ["organization_id"])
    op.create_index("ix_audit_events_patient_id", "audit_events", ["patient_id"])
    op.create_index("ix_audit_events_action_type", "audit_events", ["action_type"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])

    # 7. Model versions & evaluations & fairness reports
    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("disease", sa.String(length=48), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "algorithm",
            sa.String(length=64),
            nullable=False,
            server_default="XGBoost+SigmoidCalib+MAPIE",
        ),
        sa.Column("artifact_path", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="approved"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("thresholds_json", sa.JSON(), nullable=False),
        sa.Column("training_dataset", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "approved_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_model_versions_disease", "model_versions", ["disease"])
    op.create_index("ix_model_versions_version", "model_versions", ["version"], unique=True)
    op.create_index("ix_model_versions_is_active", "model_versions", ["is_active"])

    op.create_table(
        "model_evaluations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "model_version_id",
            sa.Integer(),
            sa.ForeignKey("model_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dataset_name", sa.String(length=120), nullable=False),
        sa.Column("split_name", sa.String(length=48), nullable=False, server_default="test"),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("auroc", sa.Float(), nullable=True),
        sa.Column("auprc", sa.Float(), nullable=True),
        sa.Column("sensitivity", sa.Float(), nullable=True),
        sa.Column("specificity", sa.Float(), nullable=True),
        sa.Column("precision", sa.Float(), nullable=True),
        sa.Column("f1", sa.Float(), nullable=True),
        sa.Column("brier_score", sa.Float(), nullable=True),
        sa.Column("calibration_ece", sa.Float(), nullable=True),
        sa.Column("conformal_coverage", sa.Float(), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_model_evaluations_model_version_id", "model_evaluations", ["model_version_id"]
    )

    op.create_table(
        "fairness_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "model_version_id",
            sa.Integer(),
            sa.ForeignKey("model_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("disease", sa.String(length=48), nullable=False),
        sa.Column("dataset_name", sa.String(length=120), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("alerts_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_fairness_reports_model_version_id", "fairness_reports", ["model_version_id"])
    op.create_index("ix_fairness_reports_disease", "fairness_reports", ["disease"])

    # 8. Alerts, Outcomes, Documents, Notifications, Settings
    op.create_table(
        "clinical_alerts",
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
            "audit_id",
            sa.Integer(),
            sa.ForeignKey("prediction_audits.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_doctor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("alert_type", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="open"),
        sa.Column("dedup_key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "acknowledged_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "resolved_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clinical_alerts_patient_id", "clinical_alerts", ["patient_id"])
    op.create_index("ix_clinical_alerts_assigned_doctor_id", "clinical_alerts", ["assigned_doctor_id"])
    op.create_index("ix_clinical_alerts_organization_id", "clinical_alerts", ["organization_id"])
    op.create_index("ix_clinical_alerts_alert_type", "clinical_alerts", ["alert_type"])
    op.create_index("ix_clinical_alerts_severity", "clinical_alerts", ["severity"])
    op.create_index("ix_clinical_alerts_status", "clinical_alerts", ["status"])
    op.create_index("ix_clinical_alerts_dedup_key", "clinical_alerts", ["dedup_key"])

    op.create_table(
        "alert_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "alert_id",
            sa.Integer(),
            sa.ForeignKey("clinical_alerts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_email", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_alert_history_alert_id", "alert_history", ["alert_id"])

    op.create_table(
        "clinical_outcomes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "audit_id",
            sa.Integer(),
            sa.ForeignKey("prediction_audits.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.Column("recorded_by_email", sa.String(length=255), nullable=False),
        sa.Column("follow_up_date", sa.Date(), nullable=False),
        sa.Column("outcome_status", sa.String(length=32), nullable=False),
        sa.Column(
            "target_disease",
            sa.String(length=32),
            nullable=False,
            server_default="cardiovascular",
        ),
        sa.Column("observed_positive", sa.Boolean(), nullable=True),
        sa.Column("clinician_assessment", sa.Text(), nullable=False),
        sa.Column("supporting_observations", sa.Text(), nullable=True),
        sa.Column("follow_up_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clinical_outcomes_audit_id", "clinical_outcomes", ["audit_id"])
    op.create_index("ix_clinical_outcomes_patient_id", "clinical_outcomes", ["patient_id"])
    op.create_index("ix_clinical_outcomes_follow_up_date", "clinical_outcomes", ["follow_up_date"])
    op.create_index("ix_clinical_outcomes_outcome_status", "clinical_outcomes", ["outcome_status"])

    op.create_table(
        "patient_documents",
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
            "uploaded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("uploaded_by_email", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False, server_default="lab_report"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False, unique=True),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("scan_status", sa.String(length=32), nullable=False, server_default="clean"),
        sa.Column(
            "is_released_to_patient",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_patient_documents_patient_id", "patient_documents", ["patient_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "alert_id",
            sa.Integer(),
            sa.ForeignKey("clinical_alerts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="in_app"),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])

    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=96), nullable=False, unique=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("value_type", sa.String(length=24), nullable=False, server_default="string"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "updated_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_system_settings_key", "system_settings", ["key"], unique=True)


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_table("notifications")
    op.drop_table("patient_documents")
    op.drop_table("clinical_outcomes")
    op.drop_table("alert_history")
    op.drop_table("clinical_alerts")
    op.drop_table("fairness_reports")
    op.drop_table("model_evaluations")
    op.drop_table("model_versions")
    op.drop_table("audit_events")
    with op.batch_alter_table("clinician_feedback") as batch_op:
        batch_op.drop_column("follow_up_decision")
    with op.batch_alter_table("prediction_audits") as batch_op:
        batch_op.drop_column("limitations_json")
        batch_op.drop_column("review_status")
        batch_op.drop_column("data_quality_status")
        batch_op.drop_column("model_version")
        batch_op.drop_column("model_name")
    op.drop_table("visit_revisions")
    with op.batch_alter_table("visits") as batch_op:
        batch_op.drop_index("ix_visits_doctor_id")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("clinician_diagnosis")
        batch_op.drop_column("symptoms")
        batch_op.drop_column("oxygen_saturation")
        batch_op.drop_column("body_temperature")
        batch_op.drop_column("respiratory_rate")
        batch_op.drop_column("weight_kg")
        batch_op.drop_column("height_cm")
        batch_op.drop_column("doctor_id")
    op.drop_table("consent_records")
    op.drop_table("allergies")
    op.drop_table("medical_conditions")
    op.drop_table("patient_assignments")
    with op.batch_alter_table("patients") as batch_op:
        batch_op.drop_index("ix_patients_is_active")
        batch_op.drop_index("ix_patients_patient_user_id")
        batch_op.drop_index("ix_patients_assigned_doctor_id")
        batch_op.drop_index("ix_patients_organization_id")
        batch_op.drop_index("ix_patients_mrn")
        batch_op.drop_column("deactivation_reason")
        batch_op.drop_column("deactivated_at")
        batch_op.drop_column("is_active")
        batch_op.drop_column("consent_status")
        batch_op.drop_column("patient_user_id")
        batch_op.drop_column("assigned_doctor_id")
        batch_op.drop_column("clinic_id")
        batch_op.drop_column("organization_id")
        batch_op.drop_column("emergency_contact_phone")
        batch_op.drop_column("emergency_contact_name")
        batch_op.drop_column("address")
        batch_op.drop_column("email")
        batch_op.drop_column("phone")
        batch_op.drop_column("date_of_birth")
        batch_op.drop_column("mrn")
    op.drop_table("password_reset_tokens")
    op.drop_table("login_attempts")
    op.drop_table("user_sessions")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_organization_id")
        batch_op.drop_index("ix_users_role")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("last_login_at")
        batch_op.drop_column("locked_until")
        batch_op.drop_column("failed_login_attempts")
        batch_op.drop_column("clinic_id")
        batch_op.drop_column("organization_id")
        batch_op.drop_column("role_id")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("clinics")
    op.drop_table("organizations")
