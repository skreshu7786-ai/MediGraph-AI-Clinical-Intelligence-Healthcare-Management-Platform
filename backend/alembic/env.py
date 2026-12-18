"""Alembic migration environment importing all MediGraph ORM models."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.admin.models import Notification, SystemSetting  # noqa: F401
from app.alerts.models import AlertHistory, ClinicalAlert  # noqa: F401
from app.audit.models import AuditEvent, ClinicianFeedback, PredictionAudit  # noqa: F401
from app.auth.models import (  # noqa: F401
    LoginAttempt,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    User,
    UserSession,
)
from app.communications.models import Appointment, SecureMessage  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base
from app.fairness.models import FairnessReport  # noqa: F401
from app.monitoring.models import MonitoringThreshold, VitalTelemetry  # noqa: F401
from app.orgs.models import Clinic, Organization  # noqa: F401
from app.outcomes.models import ClinicalOutcome  # noqa: F401
from app.patients.models import (  # noqa: F401
    Allergy,
    ConsentRecord,
    MedicalCondition,
    MedicationRecord,
    Patient,
    PatientAssignment,
)
from app.predict.models import ModelEvaluation, ModelVersion  # noqa: F401
from app.reports.models import LabExtraction, PatientDocument  # noqa: F401
from app.visits.models import Visit, VisitRevision  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
# Escape '%' for configparser BasicInterpolation (e.g. URL-encoded passwords with %40)
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
