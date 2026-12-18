"""End-to-end automated tests for Phase 2-6 advanced MediGraph AI modules."""

from __future__ import annotations

import os
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_DB_PATH = Path(__file__).resolve().parent / "test_advanced.db"
TEST_UPLOAD_DIR = Path(__file__).resolve().parent / "test_adv_uploads"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "pytest-advanced-secret-key-not-for-prod"
os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)

from app.auth.models import User  # noqa: E402
from app.auth.rbac import ensure_rbac_seeded  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, engine, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.orgs.models import Organization  # noqa: E402
from app.patients.models import Patient  # noqa: E402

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
def adv_client():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR)

    os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
    os.environ["APP_ENV"] = "test"
    os.environ["UPLOAD_DIR"] = str(TEST_UPLOAD_DIR)
    get_settings.cache_clear()
    alembic_cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(Path(__file__).resolve().parent.parent / "alembic"))
    command.upgrade(alembic_cfg, "head")

    db = TestingSessionLocal()
    try:
        ensure_rbac_seeded(db)
        org_a = Organization(name="Adv Org A", code="ADV-A", org_type="hospital")
        org_b = Organization(name="Adv Org B", code="ADV-B", org_type="clinic")
        db.add_all([org_a, org_b])
        db.flush()

        doc_a = User(
            email="adv.doc@medigraph.test",
            full_name="Dr. Adv Alpha",
            hashed_password=hash_password("AdvPass123!"),
            role="doctor",
            organization_id=org_a.id,
        )
        doc_b = User(
            email="adv.docb@medigraph.test",
            full_name="Dr. Adv Beta",
            hashed_password=hash_password("AdvPass123!"),
            role="doctor",
            organization_id=org_b.id,
        )
        admin_a = User(
            email="adv.admin@medigraph.test",
            full_name="Admin Adv Alpha",
            hashed_password=hash_password("AdvPass123!"),
            role="admin",
            organization_id=org_a.id,
        )
        pat_user = User(
            email="adv.patient@medigraph.test",
            full_name="Adv Portal Patient",
            hashed_password=hash_password("AdvPass123!"),
            role="patient",
            organization_id=org_a.id,
        )
        db.add_all([doc_a, doc_b, admin_a, pat_user])
        db.flush()

        patient = Patient(
            external_code="ADV-P01",
            mrn="ADV-P01",
            full_name="Adv Portal Patient",
            age=52.0,
            sex=0,
            organization_id=org_a.id,
            assigned_doctor_id=doc_a.id,
            patient_user_id=pat_user.id,
            consent_status="granted",
        )
        db.add(patient)
        db.commit()
    finally:
        db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_UPLOAD_DIR.exists():
        shutil.rmtree(TEST_UPLOAD_DIR)


def _login_with_pw(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _login(client: TestClient, email: str) -> dict[str, str]:
    return _login_with_pw(client, email, "AdvPass123!")


def test_medications_allergy_safety_and_fhir(adv_client: TestClient) -> None:
    doc_h = _login(adv_client, "adv.doc@medigraph.test")
    doc_b_h = _login(adv_client, "adv.docb@medigraph.test")
    pats = adv_client.get("/api/v1/patients", headers=doc_h).json()
    pid = pats[0]["id"]

    # Record Penicillin allergy
    al = adv_client.post(
        f"/api/v1/patients/{pid}/allergies",
        json={"allergen": "Penicillin", "reaction": "Rash", "severity": "severe"},
        headers=doc_h,
    )
    assert al.status_code == 201

    # Prescribing Amoxicillin without acknowledgment must block (409 allergy conflict)
    conflict = adv_client.post(
        f"/api/v1/patients/{pid}/medications",
        json={
            "medication_name": "Amoxicillin",
            "dosage": "500 mg",
            "frequency": "TID",
            "start_date": str(date.today()),
        },
        headers=doc_h,
    )
    assert conflict.status_code == 409

    # Safe prescription succeeds
    ok_med = adv_client.post(
        f"/api/v1/patients/{pid}/medications",
        json={
            "medication_name": "Metformin",
            "rxnorm_code": "860975",
            "dosage": "500 mg",
            "frequency": "BID",
            "start_date": str(date.today()),
        },
        headers=doc_h,
    )
    assert ok_med.status_code == 201, ok_med.text
    med_id = ok_med.json()["id"]

    # Cross-org doctor blocked from reading or adding medication
    assert adv_client.get(f"/api/v1/patients/{pid}/medications", headers=doc_b_h).status_code == 403

    # FHIR MedicationRequest returns compliant resource
    fhir_meds = adv_client.get(f"/api/v1/fhir/MedicationRequest?patient_id={pid}", headers=doc_h)
    assert fhir_meds.status_code == 200
    bundle = fhir_meds.json()
    assert bundle["total"] >= 1
    assert bundle["entry"][0]["resource"]["resourceType"] == "MedicationRequest"

    # Discontinue medication
    upd = adv_client.patch(
        f"/api/v1/patients/{pid}/medications/{med_id}",
        json={"status": "discontinued", "end_date": str(date.today())},
        headers=doc_h,
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "discontinued"


def test_appointments_missed_followup_and_secure_messaging(adv_client: TestClient) -> None:
    doc_h = _login(adv_client, "adv.doc@medigraph.test")
    pat_h = _login(adv_client, "adv.patient@medigraph.test")
    doc_b_h = _login(adv_client, "adv.docb@medigraph.test")
    pid = adv_client.get("/api/v1/patients", headers=doc_h).json()[0]["id"]

    # Seed an overdue appointment cleanly to verify check-missed alert sweep
    from datetime import datetime, timezone
    from app.communications.models import Appointment

    db = TestingSessionLocal()
    try:
        doc_row = db.query(User).filter(User.email == "adv.doc@medigraph.test").first()
        overdue = Appointment(
            patient_id=pid,
            doctor_id=doc_row.id,
            organization_id=doc_row.organization_id,
            scheduled_at=datetime.now(timezone.utc) - timedelta(days=2),
            appointment_date=date.today() - timedelta(days=2),
            appointment_time="09:00",
            appointment_type="follow_up",
            status="Pending",
            reason="Overdue check",
        )
        db.add(overdue)
        db.commit()
    finally:
        db.close()

    # Patient books future appointment -> Pending
    future_date = (date.today() + timedelta(days=3)).isoformat()
    req_appt = adv_client.post(
        "/api/v1/communications/appointments",
        json={
            "appointment_date": future_date,
            "appointment_time": "10:00",
            "appointment_type": "Online",
            "reason": "HbA1c follow-up check",
            "description": "Review quarterly glucose log",
        },
        headers=pat_h,
    )
    assert req_appt.status_code == 201, req_appt.text
    appt_id = req_appt.json()["id"]
    assert req_appt.json()["status"] == "Pending"

    # Cross-org doctor cannot access or message this patient
    assert adv_client.get(f"/api/v1/communications/messages/{pid}", headers=doc_b_h).status_code == 403

    # Check missed appointments sweeps overdue active slots and triggers missed_follow_up alert
    sweep = adv_client.post("/api/v1/communications/appointments/check-missed", headers=doc_h)
    assert sweep.status_code == 200
    assert sweep.json()["flagged_missed"] >= 1

    alerts = adv_client.get(f"/api/v1/alerts?patient_id={pid}&alert_type=missed_follow_up", headers=doc_h).json()
    assert len(alerts) >= 1

    # Secure messaging roundtrip patient <-> assigned doctor
    m1 = adv_client.post(
        f"/api/v1/communications/messages/{pid}",
        json={"subject": "Question", "body": "Can I reschedule for Friday morning?"},
        headers=pat_h,
    )
    assert m1.status_code == 201
    m2 = adv_client.post(
        f"/api/v1/communications/messages/{pid}",
        json={"subject": "Re: Question", "body": "Confirmed for Friday at 10 AM."},
        headers=doc_h,
    )
    assert m2.status_code == 201
    thread = adv_client.get(f"/api/v1/communications/messages/{pid}", headers=pat_h).json()
    assert len(thread) >= 2
    assert adv_client.get(f"/api/v1/communications/appointments/{appt_id}", headers=doc_h).status_code == 200


def test_complete_patient_appointment_workflow_and_security(adv_client: TestClient) -> None:
    # 1. Register a brand new patient and log in
    reg = adv_client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.patient@medigraph.test",
            "full_name": "New Self-Registered Patient",
            "password": "PatientPass123!",
            "role": "patient",
            "organization_code": "ADV-A",
        },
    )
    assert reg.status_code == 201, reg.text
    pat_h = _login_with_pw(adv_client, "new.patient@medigraph.test", "PatientPass123!")
    doc_h = _login(adv_client, "adv.doc@medigraph.test")

    # 2. Portal profile auto-linked on registration (prevents patient_id=0 404 bug)
    portal = adv_client.get("/api/v1/portal/me", headers=pat_h)
    assert portal.status_code == 200
    assert portal.json()["linked"] is True
    new_pat_id = portal.json()["patient"]["id"]

    # 3. Load available doctors & availability slots
    docs = adv_client.get("/api/v1/communications/doctors", headers=pat_h)
    assert docs.status_code == 200
    doc_list = docs.json()
    assert len(doc_list) >= 1
    doc_id = doc_list[0]["id"]

    target_date = (date.today() + timedelta(days=5)).isoformat()
    avail = adv_client.get(
        f"/api/v1/communications/doctors/{doc_id}/availability?appointment_date={target_date}",
        headers=pat_h,
    )
    assert avail.status_code == 200
    assert any(s["time"] == "14:00" and s["available"] for s in avail.json()["slots"])

    # 4. Book appointment as patient
    booked = adv_client.post(
        "/api/v1/communications/appointments",
        json={
            "doctor_id": doc_id,
            "appointment_date": target_date,
            "appointment_time": "14:00",
            "appointment_type": "Online",
            "reason": "Blood pressure follow-up consultation",
            "description": "Home cuff averaging 142/88 mmHg",
        },
        headers=pat_h,
    )
    assert booked.status_code == 201, booked.text
    appt1_id = booked.json()["id"]
    assert booked.json()["status"] == "Pending"

    # 5. Doctor sees Pending request & receives notification, then accepts -> Confirmed
    doc_my = adv_client.get("/api/v1/communications/appointments/my", headers=doc_h).json()
    assert any(a["id"] == appt1_id and a["status"] == "Pending" for a in doc_my)
    doc_notifs = adv_client.get("/api/v1/admin/notifications", headers=doc_h).json()
    assert any("Pending" in n["title"] for n in doc_notifs)

    conf = adv_client.patch(
        f"/api/v1/communications/appointments/{appt1_id}/status",
        json={"status": "Confirmed"},
        headers=doc_h,
    )
    assert conf.status_code == 200
    assert conf.json()["status"] == "Confirmed"

    # Patient sees Confirmed and notification; booked slot becomes unavailable
    pat_my = adv_client.get("/api/v1/communications/appointments/my", headers=pat_h).json()
    assert any(a["id"] == appt1_id and a["status"] == "Confirmed" for a in pat_my)
    avail_after = adv_client.get(
        f"/api/v1/communications/doctors/{doc_id}/availability?appointment_date={target_date}",
        headers=pat_h,
    ).json()
    slot_1400 = next(s for s in avail_after["slots"] if s["time"] == "14:00")
    assert slot_1400["available"] is False

    # 6. Test Rejection (requires rejection_reason)
    b2 = adv_client.post(
        "/api/v1/communications/appointments",
        json={
            "doctor_id": doc_id,
            "appointment_date": target_date,
            "appointment_time": "15:00",
            "appointment_type": "In-person",
            "reason": "Annual lab review",
        },
        headers=pat_h,
    )
    assert b2.status_code == 201
    appt2_id = b2.json()["id"]
    assert (
        adv_client.patch(
            f"/api/v1/communications/appointments/{appt2_id}/status",
            json={"status": "Rejected"},
            headers=doc_h,
        ).status_code
        == 422
    )
    rej = adv_client.patch(
        f"/api/v1/communications/appointments/{appt2_id}/status",
        json={"status": "Rejected", "rejection_reason": "Morning clinic only for In-person"},
        headers=doc_h,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "Rejected"
    assert "Morning clinic" in rej.json()["rejection_reason"]

    # 7. Test Reschedule Proposal & Patient Acceptance + Delete Cancellation
    b3 = adv_client.post(
        "/api/v1/communications/appointments",
        json={
            "doctor_id": doc_id,
            "appointment_date": target_date,
            "appointment_time": "16:00",
            "appointment_type": "Online",
            "reason": "Lipid panel check",
        },
        headers=pat_h,
    )
    assert b3.status_code == 201
    appt3_id = b3.json()["id"]
    next_day = (date.today() + timedelta(days=6)).isoformat()
    prop = adv_client.patch(
        f"/api/v1/communications/appointments/{appt3_id}/status",
        json={"status": "Reschedule Requested", "proposed_date": next_day, "proposed_time": "11:30"},
        headers=doc_h,
    )
    assert prop.status_code == 200
    assert prop.json()["status"] == "Reschedule Requested"

    acc = adv_client.patch(
        f"/api/v1/communications/appointments/{appt3_id}/status",
        json={"status": "Confirmed"},
        headers=pat_h,
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == "Confirmed"
    assert acc.json()["appointment_date"] == next_day
    assert acc.json()["appointment_time"] == "11:30"

    canc = adv_client.delete(f"/api/v1/communications/appointments/{appt3_id}", headers=pat_h)
    assert canc.status_code == 200
    assert canc.json()["status"] == "Cancelled"

    # 8. Negative & Security Tests
    # Unauthenticated -> 401
    assert adv_client.post("/api/v1/communications/appointments", json={}).status_code == 401
    # Invalid doctor_id -> 404
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={"doctor_id": 99999, "appointment_date": target_date, "appointment_time": "09:00", "reason": "Test"},
            headers=pat_h,
        ).status_code
        == 404
    )
    # Patient booking for another patient -> 403
    other_pid = adv_client.get("/api/v1/patients", headers=doc_h).json()[0]["id"]
    assert other_pid != new_pat_id
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={
                "patient_id": other_pid,
                "doctor_id": doc_id,
                "appointment_date": target_date,
                "appointment_time": "09:30",
                "reason": "Cross patient attempt",
            },
            headers=pat_h,
        ).status_code
        == 403
    )
    # Invalid patient_id by doctor -> 404
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={"patient_id": 99999, "doctor_id": doc_id, "appointment_date": target_date, "appointment_time": "09:30", "reason": "Invalid pat"},
            headers=doc_h,
        ).status_code
        == 404
    )
    # Past date -> 422
    past_date = (date.today() - timedelta(days=1)).isoformat()
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={"doctor_id": doc_id, "appointment_date": past_date, "appointment_time": "10:00", "reason": "Past date test"},
            headers=pat_h,
        ).status_code
        == 422
    )
    # Duplicate / overlapping slot -> 409
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={"doctor_id": doc_id, "appointment_date": target_date, "appointment_time": "14:00", "reason": "Double booking"},
            headers=pat_h,
        ).status_code
        == 409
    )
    # Missing required fields -> 422
    assert (
        adv_client.post(
            "/api/v1/communications/appointments",
            json={"doctor_id": doc_id, "appointment_date": target_date, "appointment_time": "10:30"},
            headers=pat_h,
        ).status_code
        == 422
    )


def test_lab_ocr_extraction_reference_ranges_and_manual_verification(adv_client: TestClient) -> None:
    doc_h = _login(adv_client, "adv.doc@medigraph.test")
    pid = adv_client.get("/api/v1/patients", headers=doc_h).json()[0]["id"]

    lab_txt = (
        b"CLINICAL LABORATORY REPORT\n"
        b"Fasting Glucose: 146 mg/dL\n"
        b"HbA1c: 7.4%\n"
        b"Total Cholesterol: 238 mg/dL\n"
        b"LDL Cholesterol: 158 mg/dL\n"
        b"HDL Cholesterol: 36 mg/dL\n"
        b"Triglycerides: 210 mg/dL\n"
        b"Serum Creatinine: 1.4 mg/dL\n"
    )
    up = adv_client.post(
        f"/api/v1/reports/patients/{pid}/documents",
        data={"title": "Metabolic Panel TXT", "category": "lab_report", "is_released_to_patient": "true"},
        files={"file": ("metabolic_panel.txt", lab_txt, "text/plain")},
        headers=doc_h,
    )
    assert up.status_code == 201, up.text
    doc_id = up.json()["id"]

    # Visits count before extraction verification must remain 0
    assert len(adv_client.get(f"/api/v1/patients/{pid}/visits", headers=doc_h).json()) == 0

    ext = adv_client.post(f"/api/v1/reports/documents/{doc_id}/extract", headers=doc_h)
    assert ext.status_code == 200, ext.text
    ej = ext.json()
    assert ej["status"] == "pending_review"
    assert ej["extracted_values"]["hba1c"] == 7.4
    assert ej["reference_flags"]["hba1c"]["is_abnormal"] is True
    assert ej["reference_flags"]["hdl_cholesterol"]["status"] == "low"

    # Unverified OCR never modifies patient visits
    assert len(adv_client.get(f"/api/v1/patients/{pid}/visits", headers=doc_h).json()) == 0

    # Verify with manual correction and commit to new visit
    ver = adv_client.post(
        f"/api/v1/reports/lab-extractions/{ej['id']}/verify",
        json={
            "action": "verify",
            "corrected_values": {"hba1c": 7.2},
            "create_new_visit_date": str(date.today()),
            "reviewer_notes": "Confirmed against analyzer printout",
        },
        headers=doc_h,
    )
    assert ver.status_code == 200, ver.text
    assert ver.json()["status"] == "verified"
    assert ver.json()["extracted_values"]["hba1c"] == 7.2

    visits = adv_client.get(f"/api/v1/patients/{pid}/visits", headers=doc_h).json()
    assert len(visits) == 1
    assert visits[0]["hba1c"] == 7.2
    assert visits[0]["fasting_glucose"] == 146.0


def test_realtime_monitoring_websocket_simulation_and_escalation(adv_client: TestClient) -> None:
    doc_h = _login(adv_client, "adv.doc@medigraph.test")
    admin_h = _login(adv_client, "adv.admin@medigraph.test")
    doc_token = doc_h["Authorization"].split(" ", 1)[1]
    pid = adv_client.get("/api/v1/patients", headers=doc_h).json()[0]["id"]

    # Update clinician thresholds
    th = adv_client.put(
        f"/api/v1/monitoring/patients/{pid}/thresholds",
        json={"hr_min": 55, "hr_max": 110, "sbp_min": 85, "sbp_max": 150, "dbp_max": 95, "spo2_min": 93, "temp_min": 35.5, "temp_max": 38.0, "glucose_min": 65, "glucose_max": 200},
        headers=doc_h,
    )
    assert th.status_code == 200

    # Connect WebSocket & stream simulated abnormal vital
    with adv_client.websocket_connect(f"/api/v1/monitoring/ws/{pid}?token={doc_token}") as ws:
        hello = ws.receive_json()
        assert hello["event"] == "connected"

        sim = adv_client.post(
            f"/api/v1/monitoring/patients/{pid}/simulate?trigger_abnormal=true",
            headers=doc_h,
        )
        assert sim.status_code == 201, sim.text
        sj = sim.json()
        assert sj["is_simulated"] is True
        assert sj["source_type"] == "simulated_device"
        assert sj["is_abnormal"] is True

        ws_ev = ws.receive_json()
        assert ws_ev["event"] == "telemetry_update"
        assert ws_ev["data"]["is_simulated"] is True

    # Trigger manual abnormal vital & verify escalation workflow
    man = adv_client.post(
        f"/api/v1/monitoring/patients/{pid}/telemetry",
        json={"source_type": "manual", "heart_rate": 135, "systolic_bp": 175, "oxygen_saturation": 90},
        headers=doc_h,
    )
    assert man.status_code == 201
    assert man.json()["is_simulated"] is False

    # Escalate the real abnormal_vital alert
    alerts = adv_client.get(f"/api/v1/alerts?patient_id={pid}&alert_type=abnormal_vital", headers=doc_h).json()
    real_alerts = [a for a in alerts if "[SIMULATED]" not in a["title"]]
    assert len(real_alerts) >= 1
    esc = adv_client.post(
        f"/api/v1/alerts/{real_alerts[0]['id']}/escalate",
        json={"comment": "Escalating severe tachycardia/hypoxia"},
        headers=doc_h,
    )
    assert esc.status_code == 200
    assert esc.json()["escalation_level"] >= 1
    assert esc.json()["severity"] == "critical"

    # Admin received escalated notification
    notifs = adv_client.get("/api/v1/admin/notifications", headers=admin_h).json()
    assert any("[ESCALATED" in n["title"] for n in notifs)


def test_ml_governance_drift_and_enriched_dashboard(adv_client: TestClient) -> None:
    doc_h = _login(adv_client, "adv.doc@medigraph.test")
    admin_h = _login(adv_client, "adv.admin@medigraph.test")
    pid = adv_client.get("/api/v1/patients", headers=doc_h).json()[0]["id"]

    # Register approved active ModelVersion records in governance registry
    db = TestingSessionLocal()
    try:
        from app.predict.models import ModelVersion

        db.add(
            ModelVersion(
                disease="cardiovascular",
                version="cvd-xgb-v1.1-governed",
                artifact_path="cardiovascular_risk_bundle.joblib",
                status="approved",
                is_active=True,
            )
        )
        db.add(
            ModelVersion(
                disease="diabetes",
                version="dm-xgb-v1.1-governed",
                artifact_path="diabetes_risk_bundle.joblib",
                status="approved",
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    # Record second visit so reliability is high and run 5 predictions for drift monitor
    for _ in range(5):
        pr = adv_client.post(
            "/api/v1/predictions",
            json={
                "patient_id": pid,
                "clinical_inputs": {
                    "systolic_bp": 148,
                    "diastolic_bp": 90,
                    "heart_rate": 84,
                    "bmi": 29.8,
                    "fasting_glucose": 146,
                    "hba1c": 7.2,
                    "total_cholesterol": 238,
                    "ldl_cholesterol": 158,
                    "hdl_cholesterol": 36,
                    "creatinine": 1.1,
                },
                "include_counterfactuals": False,
                "include_graph": False,
            },
            headers=doc_h,
        )
        assert pr.status_code == 200, pr.text
        assert pr.json()["model_version"] == "cvd-xgb-v1.1-governed|dm-xgb-v1.1-governed"

    drift = adv_client.get("/api/v1/fairness/drift", headers=doc_h)
    assert drift.status_code == 200, drift.text
    dj = drift.json()
    assert dj["cardiovascular"]["sample_size"] >= 5
    assert dj["cardiovascular"]["overall_status"] in {"stable", "moderate_drift", "significant_drift"}

    # Check enriched analytics dashboard payload
    dash = adv_client.get("/api/v1/dashboard/summary", headers=admin_h)
    assert dash.status_code == 200
    body = dash.json()
    assert body["counts"]["active_doctors"] >= 1
    assert body["cardiovascular_stats"]["assessed_count"] >= 5
    assert body["diabetes_stats"]["assessed_count"] >= 5
    assert "confirmed" in body["follow_up_stats"]
    assert "escalated" in body["alert_stats"]
    assert isinstance(body["population_trends"], list)

    # Admin system-health is org-scoped (sees 2 org-A patients: seeded + self-registered, not org-B)
    hlth = adv_client.get("/api/v1/admin/system-health", headers=admin_h)
    assert hlth.status_code == 200
    assert hlth.json()["counts"]["patients"] == 2

    # Org admin cannot modify global system settings (restricted to super_admin)
    assert (
        adv_client.put(
            "/api/v1/admin/settings/test_key",
            json={"value": "123", "value_type": "int"},
            headers=admin_h,
        ).status_code
        == 403
    )
