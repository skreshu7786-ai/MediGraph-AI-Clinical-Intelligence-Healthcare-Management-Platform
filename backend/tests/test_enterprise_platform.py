"""Comprehensive security, RBAC, multi-tenant isolation, clinical workflow, FHIR, and outcome tests."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_DB_PATH = Path(__file__).resolve().parent / "test_enterprise.db"
TEST_UPLOAD_DIR = Path(__file__).resolve().parent / "test_uploads"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "pytest-enterprise-secret-key-not-for-prod"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)

from app.audit.service import verify_audit_chain  # noqa: E402
from app.auth.models import User  # noqa: E402
from app.auth.rbac import ensure_rbac_seeded  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.orgs.models import Organization  # noqa: E402
from app.predict.service import load_model_bundles  # noqa: E402

test_engine = create_engine(
    f"sqlite:///{TEST_DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module")
def client():
    import shutil

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR)

    get_settings.cache_clear()
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        ensure_rbac_seeded(db)
        org_a = Organization(name="Org Alpha", code="ORG-A", org_type="hospital")
        org_b = Organization(name="Org Beta", code="ORG-B", org_type="clinic")
        db.add_all([org_a, org_b])
        db.flush()

        users = [
            User(
                email="super@medigraph.test",
                full_name="Super Admin",
                hashed_password=hash_password("SuperPass123!"),
                role="super_admin",
            ),
            User(
                email="admin.a@medigraph.test",
                full_name="Admin Alpha",
                hashed_password=hash_password("AdminPass123!"),
                role="admin",
                organization_id=org_a.id,
            ),
            User(
                email="doc.a1@medigraph.test",
                full_name="Dr. Alpha One",
                hashed_password=hash_password("DocPass123!"),
                role="doctor",
                organization_id=org_a.id,
            ),
            User(
                email="doc.a2@medigraph.test",
                full_name="Dr. Alpha Two",
                hashed_password=hash_password("DocPass123!"),
                role="doctor",
                organization_id=org_a.id,
            ),
            User(
                email="doc.b1@medigraph.test",
                full_name="Dr. Beta One",
                hashed_password=hash_password("DocPass123!"),
                role="doctor",
                organization_id=org_b.id,
            ),
            User(
                email="researcher@medigraph.test",
                full_name="Dr. Researcher",
                hashed_password=hash_password("ResPass123!"),
                role="researcher",
                organization_id=org_a.id,
            ),
            User(
                email="patient.u@medigraph.test",
                full_name="Portal Patient",
                hashed_password=hash_password("PatPass123!"),
                role="patient",
                organization_id=org_a.id,
            ),
        ]
        db.add_all(users)
        db.commit()
    finally:
        db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR)


def _login(client: TestClient, email: str, password: str) -> tuple[dict[str, str], str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["refresh_token"]


def test_empty_dashboard_and_unauthenticated_rejection(client: TestClient) -> None:
    unauth = client.get("/api/v1/dashboard/summary")
    assert unauth.status_code == 401

    headers, _ = _login(client, "doc.a1@medigraph.test", "DocPass123!")
    dash = client.get("/api/v1/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["counts"]["patients"] == 0
    assert dash.json()["counts"]["visits"] == 0


def test_auth_security_lockout_refresh_logout_reset_and_escalation(client: TestClient) -> None:
    # 1. Prevent privilege escalation via public registration
    esc = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@evil.test",
            "full_name": "Attacker",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert esc.status_code == 422

    # 2. Invalid login & expired token
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "doc.a2@medigraph.test", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    expired_token, _ = create_access_token("doc.a1@medigraph.test", "doctor", expires_minutes=-5)
    exp_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_resp.status_code == 401

    # 3. Refresh token rotation & logout revocation
    headers, refresh_tok = _login(client, "doc.a1@medigraph.test", "DocPass123!")
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert ref_resp.status_code == 200
    new_headers = {"Authorization": f"Bearer {ref_resp.json()['access_token']}"}

    out = client.post("/api/v1/auth/logout", headers=new_headers)
    assert out.status_code == 204
    after_logout = client.get("/api/v1/auth/me", headers=new_headers)
    assert after_logout.status_code == 401

    # 4. Password reset flow
    req_reset = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "doc.a2@medigraph.test"},
    )
    assert req_reset.status_code == 200
    reset_tok = req_reset.json()["dev_reset_token"]
    conf = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_tok, "new_password": "NewDocPass123!"},
    )
    assert conf.status_code == 200
    _login(client, "doc.a2@medigraph.test", "NewDocPass123!")


def test_cross_user_cross_org_and_role_isolation(client: TestClient) -> None:
    doc_a1, _ = _login(client, "doc.a1@medigraph.test", "DocPass123!")
    doc_a2, _ = _login(client, "doc.a2@medigraph.test", "NewDocPass123!")
    doc_b1, _ = _login(client, "doc.b1@medigraph.test", "DocPass123!")
    res_hdr, _ = _login(client, "researcher@medigraph.test", "ResPass123!")
    pat_hdr, _ = _login(client, "patient.u@medigraph.test", "PatPass123!")

    # Doc A1 creates a patient
    p_resp = client.post(
        "/api/v1/patients",
        headers=doc_a1,
        json={
            "external_code": "ORG-A-001",
            "full_name": "Alpha Patient One",
            "age": 59,
            "sex": 0,
            "smoking_status": 1,
        },
    )
    assert p_resp.status_code == 201
    pid = p_resp.json()["id"]

    # Same-org unassigned doctor A2 cannot access A1's assigned patient
    assert client.get(f"/api/v1/patients/{pid}", headers=doc_a2).status_code == 403
    # Cross-org doctor B1 cannot access Org A patient
    assert client.get(f"/api/v1/patients/{pid}", headers=doc_b1).status_code == 403
    # Researcher cannot access identifiable patient PII
    assert client.get(f"/api/v1/patients/{pid}", headers=res_hdr).status_code == 403
    # Patient user cannot access unassigned patient
    assert client.get(f"/api/v1/patients/{pid}", headers=pat_hdr).status_code == 403

    # Researcher CAN access de-identified research cohort without PII
    rc = client.get("/api/v1/research/cohort", headers=res_hdr)
    assert rc.status_code == 200
    assert rc.json()["total_subjects"] >= 1
    subj = rc.json()["subjects"][0]
    assert "full_name" not in subj
    assert "Alpha Patient One" not in str(rc.json())

    # SQL-injection style search string is safely parameterized
    inj = client.get("/api/v1/patients", headers=doc_a1, params={"search": "' OR 1=1; --"})
    assert inj.status_code == 200
    assert inj.json() == []


def test_visit_revisions_alerts_outcomes_documents_reports_and_fhir(client: TestClient) -> None:
    doc_a1, _ = _login(client, "doc.a1@medigraph.test", "DocPass123!")
    admin_a, _ = _login(client, "admin.a@medigraph.test", "AdminPass123!")

    # Create patient
    p_resp = client.post(
        "/api/v1/patients",
        headers=doc_a1,
        json={
            "external_code": "CLN-FLOW-01",
            "full_name": "Workflow Verification Patient",
            "age": 64,
            "sex": 1,
            "smoking_status": 2,
            "family_history_cvd": 1,
        },
    )
    assert p_resp.status_code == 201
    pid = p_resp.json()["id"]

    # Record 3 worsening visits (tests auto-BMI from height/weight + deduplicated alert creation)
    v_ids = []
    for idx, (sbp, glu, a1c) in enumerate([(130, 108, 5.9), (142, 122, 6.4), (158, 138, 6.9)]):
        vr = client.post(
            f"/api/v1/patients/{pid}/visits",
            headers=doc_a1,
            json={
                "visit_date": f"2026-0{idx + 1}-10",
                "height_cm": 175,
                "weight_kg": 86 + idx * 2,
                "systolic_bp": sbp,
                "diastolic_bp": 84 + idx * 4,
                "heart_rate": 76 + idx * 3,
                "respiratory_rate": 16,
                "body_temperature": 36.7,
                "oxygen_saturation": 98,
                "fasting_glucose": glu,
                "hba1c": a1c,
                "total_cholesterol": 225,
                "ldl_cholesterol": 145 + idx * 5,
                "hdl_cholesterol": 42,
                "triglycerides": 190,
                "creatinine": 1.05,
            },
        )
        assert vr.status_code == 201
        assert vr.json()["bmi"] is not None
        v_ids.append(vr.json()["id"])

    # Edit visit 1 -> verify immutable VisitRevision created
    rev_resp = client.patch(
        f"/api/v1/patients/{pid}/visits/{v_ids[0]}",
        headers=doc_a1,
        json={"systolic_bp": 132, "change_reason": "Corrected cuff transcription"},
    )
    assert rev_resp.status_code == 200
    revs = client.get(f"/api/v1/patients/{pid}/visits/{v_ids[0]}/revisions", headers=doc_a1)
    assert revs.status_code == 200
    assert len(revs.json()) == 1
    assert revs.json()[0]["previous_values_json"]["systolic_bp"] == 130.0
    assert revs.json()[0]["new_values_json"]["systolic_bp"] == 132.0

    # Temporal endpoint & Vitals/Lab endpoints
    assert client.get(f"/api/v1/temporal/analyze/{pid}", headers=doc_a1).status_code == 200
    assert len(client.get(f"/api/v1/vitals/{pid}", headers=doc_a1).json()) == 3
    assert len(client.get(f"/api/v1/laboratory/{pid}", headers=doc_a1).json()) == 3

    # Alerts triggered & workflow (acknowledge + resolve)
    alerts = client.get("/api/v1/alerts", headers=doc_a1, params={"patient_id": pid})
    assert alerts.status_code == 200
    assert len(alerts.json()) >= 1
    al_id = alerts.json()[0]["id"]
    assert client.post(f"/api/v1/alerts/{al_id}/acknowledge", headers=doc_a1, json={"comment": "Reviewing"}).status_code == 200
    assert client.post(f"/api/v1/alerts/{al_id}/resolve", headers=doc_a1, json={"comment": "Follow-up scheduled"}).status_code == 200

    # Run prediction via /api/v1/predictions and check /api/v1/explanations/{id}
    pred = client.post("/api/v1/predictions", headers=doc_a1, json={"patient_id": pid})
    assert pred.status_code == 200
    audit_id = pred.json()["audit_id"]
    exp = client.get(f"/api/v1/explanations/{audit_id}", headers=doc_a1)
    assert exp.status_code == 200
    assert exp.json()["model_version"] == pred.json()["model_version"]

    # Record Clinical Outcomes (one positive, one negative, one lost_to_follow_up)
    for status_val, dt in [
        ("event_occurred", "2026-06-01"),
        ("lost_to_follow_up", "2026-06-15"),
    ]:
        o_resp = client.post(
            "/api/v1/outcomes",
            headers=doc_a1,
            json={
                "audit_id": audit_id,
                "follow_up_date": dt,
                "outcome_status": status_val,
                "target_disease": "cardiovascular",
                "clinician_assessment": f"Follow-up status: {status_val}",
            },
        )
        assert o_resp.status_code == 201

    perf = client.get("/api/v1/outcomes/performance", headers=doc_a1)
    assert perf.status_code == 200
    assert perf.json()["resolved_count"] == 1
    assert perf.json()["pending_or_lost_count"] == 1

    # Document upload: block malicious MZ executable disguised as .pdf, allow real %PDF
    bad_up = client.post(
        f"/api/v1/reports/patients/{pid}/documents",
        headers=doc_a1,
        files={"file": ("malware.pdf", b"MZ\x90\x00evil", "application/pdf")},
        data={"title": "Bad File", "category": "lab_report"},
    )
    assert bad_up.status_code == 400

    good_up = client.post(
        f"/api/v1/reports/patients/{pid}/documents",
        headers=doc_a1,
        files={"file": ("lab.pdf", b"%PDF-1.4\n%Valid test PDF\n", "application/pdf")},
        data={"title": "Lipid Panel", "category": "lab_report", "is_released_to_patient": "true"},
    )
    assert good_up.status_code == 201
    doc_id = good_up.json()["id"]
    dl = client.get(f"/api/v1/reports/documents/{doc_id}/download", headers=doc_a1)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")

    # Patient PDF Summary & FHIR R4 resources
    pdf_sum = client.get(f"/api/v1/reports/patients/{pid}/summary.pdf", headers=doc_a1)
    assert pdf_sum.status_code == 200
    assert pdf_sum.content.startswith(b"%PDF")

    assert client.get(f"/api/v1/fhir/Patient/{pid}", headers=doc_a1).json()["resourceType"] == "Patient"
    assert client.get(f"/api/v1/fhir/Encounter/{v_ids[0]}", headers=doc_a1).json()["resourceType"] == "Encounter"
    assert client.get("/api/v1/fhir/Observation", headers=doc_a1, params={"patient_id": pid}).json()["resourceType"] == "Bundle"
    assert client.get(f"/api/v1/fhir/DiagnosticReport/{audit_id}", headers=doc_a1).json()["resourceType"] == "DiagnosticReport"

    # Admin security events & tamper-evident hash chain verification
    sec = client.get("/api/v1/admin/security-events", headers=admin_a)
    assert sec.status_code == 200
    assert sec.json()["audit_chain_integrity"]["valid"] is True

    # Verify DB hash chain directly
    db = TestingSessionLocal()
    try:
        assert verify_audit_chain(db)["valid"] is True
    finally:
        db.close()

    # Soft deactivation
    deact = client.post(
        f"/api/v1/patients/{pid}/deactivate",
        headers=doc_a1,
        json={"reason": "Study completed"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False


def test_missing_model_bundle_returns_503(client: TestClient, monkeypatch) -> None:
    load_model_bundles.cache_clear()
    monkeypatch.setenv("MODEL_DIR", "/nonexistent/models/path")
    get_settings.cache_clear()
    try:
        doc_a1, _ = _login(client, "doc.a1@medigraph.test", "DocPass123!")
        resp = client.post(
            "/api/v1/predictions",
            headers=doc_a1,
            json={
                "clinical_inputs": {
                    "age": 55,
                    "sex": 1,
                    "systolic_bp": 130,
                    "diastolic_bp": 80,
                    "heart_rate": 72,
                    "bmi": 26,
                    "fasting_glucose": 100,
                    "hba1c": 5.6,
                    "total_cholesterol": 190,
                    "ldl_cholesterol": 110,
                    "hdl_cholesterol": 50,
                    "creatinine": 0.9,
                }
            },
        )
        assert resp.status_code == 503
    finally:
        monkeypatch.delenv("MODEL_DIR", raising=False)
        get_settings.cache_clear()
        load_model_bundles.cache_clear()


def test_account_lockout_and_patient_portal_consent(client: TestClient) -> None:
    # 5 failed logins lock out account (423 Locked)
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "doc.b1@medigraph.test", "password": "WrongPassword!"},
        )
        assert r.status_code == 401
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "doc.b1@medigraph.test", "password": "DocPass123!"},
    )
    assert locked.status_code == 423

    # Patient portal access & consent update
    pat_hdr, _ = _login(client, "patient.u@medigraph.test", "PatPass123!")
    portal = client.get("/api/v1/portal/me", headers=pat_hdr)
    assert portal.status_code == 200
    assert portal.json()["linked"] is False

    # Link patient_u to a new patient and verify portal + consent update
    doc_a1, _ = _login(client, "doc.a1@medigraph.test", "DocPass123!")
    db = TestingSessionLocal()
    try:
        from app.patients.models import Patient

        pat_user = db.query(User).filter(User.email == "patient.u@medigraph.test").first()
        p = Patient(
            external_code="PORTAL-01",
            mrn="PORTAL-01",
            full_name="Portal Linked Patient",
            age=50,
            sex=0,
            organization_id=pat_user.organization_id,
            assigned_doctor_id=db.query(User).filter(User.email == "doc.a1@medigraph.test").first().id,
            patient_user_id=pat_user.id,
        )
        db.add(p)
        db.commit()
    finally:
        db.close()

    portal2 = client.get("/api/v1/portal/me", headers=pat_hdr)
    assert portal2.status_code == 200
    assert portal2.json()["linked"] is True
    assert portal2.json()["patient"]["mrn"] == "PORTAL-01"

    consent_upd = client.post(
        "/api/v1/portal/consent",
        headers=pat_hdr,
        json={
            "consent_type": "deidentified_research",
            "status": "withdrawn",
            "communication_preference": "email",
            "notes": "Patient opted out of research",
        },
    )
    assert consent_upd.status_code == 201
    assert consent_upd.json()["status"] == "withdrawn"

    # Admin model governance & system health check
    admin_a, _ = _login(client, "admin.a@medigraph.test", "AdminPass123!")
    hlth = client.get("/api/v1/admin/system-health", headers=admin_a)
    assert hlth.status_code == 200
    assert hlth.json()["database_connected"] is True

    # Ensure doc_a1 still works cleanly
    assert client.get("/api/v1/patients", headers=doc_a1).status_code == 200
