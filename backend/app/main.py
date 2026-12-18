"""MediGraph AI FastAPI entry point with versioned /api/v1 routes and security middleware."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.admin.models import Notification, SystemSetting  # noqa: F401
from app.admin.router import admin_router, users_router
from app.alerts.models import AlertHistory, ClinicalAlert  # noqa: F401
from app.alerts.router import router as alerts_router
from app.audit.models import AuditEvent, ClinicianFeedback, PredictionAudit  # noqa: F401
from app.audit.router import dashboard_router, router as audit_router
from app.auth.models import (  # noqa: F401
    LoginAttempt,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    User,
    UserSession,
)
from app.auth.rbac import ensure_rbac_seeded
from app.auth.router import router as auth_router
from app.communications.models import Appointment, SecureMessage  # noqa: F401
from app.communications.router import router as communications_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_demo_data
from app.fairness.models import FairnessReport  # noqa: F401
from app.fairness.router import router as fairness_router
from app.fhir.router import router as fhir_router
from app.graph.router import kg_v1_router, router as graph_router
from app.monitoring.models import MonitoringThreshold, VitalTelemetry  # noqa: F401
from app.monitoring.router import router as monitoring_router
from app.orgs.models import Clinic, Organization  # noqa: F401
from app.orgs.router import orgs_router, portal_router, research_router
from app.outcomes.models import ClinicalOutcome  # noqa: F401
from app.outcomes.router import router as outcomes_router
from app.patients.models import (  # noqa: F401
    Allergy,
    ConsentRecord,
    MedicalCondition,
    MedicationRecord,
    Patient,
    PatientAssignment,
)
from app.patients.router import router as patients_router
from app.predict.models import ModelEvaluation, ModelVersion  # noqa: F401
from app.predict.router import explanations_router, predictions_router, router as predict_router
from app.reports.models import LabExtraction, PatientDocument  # noqa: F401
from app.reports.router import router as reports_router
from app.visits.measurements_router import (
    lab_router,
    reliability_router,
    temporal_router,
    visits_flat_router,
    vitals_router,
)
from app.visits.models import Visit, VisitRevision  # noqa: F401
from app.visits.router import router as visits_router

DISCLAIMER = "Decision support only. Not a diagnosis. A clinician makes the final decision."

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize RBAC and seed development data when configured."""
    settings = get_settings()
    if settings.APP_ENV == "development":
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            ensure_rbac_seeded(db)
            seed_demo_data(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    settings.validate_production_safety()
    app = FastAPI(
        title="MediGraph AI – Clinical Intelligence & Healthcare Management API",
        version="2.0.0",
        description=(
            f"{DISCLAIMER}\n\n"
            "Enterprise clinical decision-support platform featuring organization/patient-level "
            "RBAC, longitudinal EHR & visit revisions, calibrated risk prediction, SHAP "
            "explainability, MAPIE conformal uncertainty, Neo4j knowledge graph, Fairlearn "
            "auditing, alerts, clinical outcome tracking, PDF/CSV reports, and HL7 FHIR R4."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        if settings.APP_ENV != "test":
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            if len(_RATE_BUCKETS) > 4096:
                stale = [ip for ip, dq in _RATE_BUCKETS.items() if not dq or now - dq[-1] > 60.0]
                for ip in stale:
                    _RATE_BUCKETS.pop(ip, None)
            bucket = _RATE_BUCKETS[client_ip]
            while bucket and now - bucket[0] > 60.0:
                bucket.popleft()
            if len(bucket) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                )
            bucket.append(now)

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(FileNotFoundError)
    async def missing_artifact_handler(_: Request, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc), "disclaimer": DISCLAIMER},
        )

    @app.get("/health", tags=["Health"], summary="Service & database health check")
    @app.get("/api/v1/health", tags=["Health"], summary="Versioned service health check")
    def health_check() -> dict[str, Any]:
        db_ok = True
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            db_ok = False
        return {
            "status": "ok" if db_ok else "degraded",
            "database": "connected" if db_ok else "unreachable",
            "app": settings.APP_NAME,
            "version": "2.0.0",
            "disclaimer": DISCLAIMER,
        }

    # Canonical /api/v1 versioned API routes
    v1_routers = [
        auth_router,
        users_router,
        orgs_router,
        patients_router,
        visits_router,
        visits_flat_router,
        vitals_router,
        lab_router,
        predict_router,
        predictions_router,
        explanations_router,
        reliability_router,
        temporal_router,
        graph_router,
        kg_v1_router,
        alerts_router,
        audit_router,
        dashboard_router,
        outcomes_router,
        fairness_router,
        reports_router,
        admin_router,
        portal_router,
        research_router,
        fhir_router,
        communications_router,
        monitoring_router,
    ]
    for r in v1_routers:
        app.include_router(r, prefix="/api/v1")

    # Backward-compatible root mounts for existing integrations
    for r in [
        auth_router,
        patients_router,
        visits_router,
        predict_router,
        graph_router,
        audit_router,
        fairness_router,
    ]:
        app.include_router(r)

    return app


app = create_app()
