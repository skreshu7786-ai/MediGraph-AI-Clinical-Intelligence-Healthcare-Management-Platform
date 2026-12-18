"""Development seeder for RBAC, orgs, accounts, synthetic patients, model registry, and alerts."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.admin.models import SystemSetting
from app.alerts.service import evaluate_and_trigger_visit_alerts
from app.auth.models import User
from app.auth.rbac import ensure_rbac_seeded
from app.core.config import get_settings
from app.core.neo4j_client import get_graph_service
from app.core.security import hash_password
from app.orgs.models import Clinic, Organization
from app.patients.models import Allergy, MedicalCondition, Patient, PatientAssignment
from app.predict.models import ModelEvaluation, ModelVersion
from app.visits.models import Visit
from app.visits.twin import build_digital_twin_snapshot

logger = logging.getLogger("medigraph.seed")

DEMO_PATIENTS = [
    {
        "external_code": "SYN-1001",
        "full_name": "Elena Rostova (Synthetic)",
        "age": 62.0,
        "sex": 0,
        "smoking_status": 0,
        "family_history_cvd": 1,
        "family_history_diabetes": 1,
        "pregnancies": 2,
        "notes": "Progressive cardiometabolic drift across 4 quarterly visits (early-warning demo).",
        "conditions": [
            {"condition_name": "Essential Hypertension (Stage 1)", "icd10_code": "I10", "status": "active"},
            {"condition_name": "Prediabetes / Impaired Fasting Glucose", "icd10_code": "R73.01", "status": "active"},
        ],
        "allergies": [
            {"allergen": "Penicillin", "reaction": "Urticaria", "severity": "moderate"},
        ],
        "visits": [
            {"days_ago": 270, "bmi": 28.1, "systolic_bp": 128, "diastolic_bp": 80, "heart_rate": 72, "respiratory_rate": 16, "body_temperature": 36.7, "oxygen_saturation": 98, "fasting_glucose": 102, "hba1c": 5.8, "total_cholesterol": 205, "ldl_cholesterol": 126, "hdl_cholesterol": 52, "triglycerides": 145, "creatinine": 0.88, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.2, "clinical_notes": "Baseline annual wellness visit."},
            {"days_ago": 180, "bmi": 28.9, "systolic_bp": 136, "diastolic_bp": 84, "heart_rate": 76, "respiratory_rate": 16, "body_temperature": 36.6, "oxygen_saturation": 98, "fasting_glucose": 114, "hba1c": 6.1, "total_cholesterol": 218, "ldl_cholesterol": 138, "hdl_cholesterol": 49, "triglycerides": 168, "creatinine": 0.92, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.3, "clinical_notes": "Mild upward BP and glycemic trend."},
            {"days_ago": 90, "bmi": 29.7, "systolic_bp": 144, "diastolic_bp": 88, "heart_rate": 81, "respiratory_rate": 18, "body_temperature": 36.8, "oxygen_saturation": 97, "fasting_glucose": 126, "hba1c": 6.5, "total_cholesterol": 232, "ldl_cholesterol": 149, "hdl_cholesterol": 45, "triglycerides": 192, "creatinine": 0.98, "chest_pain_type": 2, "exercise_angina": 0, "st_depression": 0.6, "symptoms": "Occasional exertional dyspnea", "clinical_notes": "Occasional exertional dyspnea noted."},
            {"days_ago": 7, "bmi": 30.4, "systolic_bp": 154, "diastolic_bp": 94, "heart_rate": 86, "respiratory_rate": 19, "body_temperature": 36.7, "oxygen_saturation": 96, "fasting_glucose": 139, "hba1c": 6.9, "total_cholesterol": 246, "ldl_cholesterol": 162, "hdl_cholesterol": 41, "triglycerides": 218, "creatinine": 1.06, "chest_pain_type": 1, "exercise_angina": 1, "st_depression": 1.1, "symptoms": "Exertional chest discomfort", "clinician_diagnosis": "Progressive cardiometabolic risk; cardiology workup ordered", "clinical_notes": "Exertional chest discomfort; multi-indicator deterioration."},
        ],
    },
    {
        "external_code": "SYN-1002",
        "full_name": "Marcus Vance (Synthetic)",
        "age": 41.0,
        "sex": 1,
        "smoking_status": 0,
        "family_history_cvd": 0,
        "family_history_diabetes": 0,
        "pregnancies": 0,
        "notes": "Low-risk healthy longitudinal trajectory.",
        "conditions": [],
        "allergies": [],
        "visits": [
            {"days_ago": 240, "bmi": 23.4, "systolic_bp": 114, "diastolic_bp": 72, "heart_rate": 64, "fasting_glucose": 88, "hba1c": 5.1, "total_cholesterol": 168, "ldl_cholesterol": 94, "hdl_cholesterol": 58, "triglycerides": 92, "creatinine": 0.90, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.0, "clinical_notes": "Normal preventive checkup."},
            {"days_ago": 120, "bmi": 23.2, "systolic_bp": 112, "diastolic_bp": 70, "heart_rate": 63, "fasting_glucose": 86, "hba1c": 5.1, "total_cholesterol": 165, "ldl_cholesterol": 91, "hdl_cholesterol": 60, "triglycerides": 88, "creatinine": 0.89, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.0, "clinical_notes": "Stable vitals."},
            {"days_ago": 14, "bmi": 23.1, "systolic_bp": 115, "diastolic_bp": 72, "heart_rate": 62, "fasting_glucose": 87, "hba1c": 5.0, "total_cholesterol": 164, "ldl_cholesterol": 89, "hdl_cholesterol": 61, "triglycerides": 86, "creatinine": 0.90, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.0, "clinical_notes": "All biomarkers within optimal range."},
        ],
    },
    {
        "external_code": "SYN-1003",
        "full_name": "Priya Nair (Synthetic)",
        "age": 54.0,
        "sex": 0,
        "smoking_status": 1,
        "family_history_cvd": 0,
        "family_history_diabetes": 1,
        "pregnancies": 3,
        "notes": "Moderate metabolic risk with elevated fasting glucose and borderline BP.",
        "conditions": [
            {"condition_name": "Impaired Glucose Tolerance", "icd10_code": "R73.02", "status": "active"},
        ],
        "allergies": [],
        "visits": [
            {"days_ago": 200, "bmi": 29.2, "systolic_bp": 130, "diastolic_bp": 82, "heart_rate": 74, "fasting_glucose": 118, "hba1c": 6.2, "total_cholesterol": 204, "ldl_cholesterol": 124, "hdl_cholesterol": 46, "triglycerides": 176, "creatinine": 0.82, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.1, "clinical_notes": "Prediabetic range glycemia."},
            {"days_ago": 100, "bmi": 29.0, "systolic_bp": 132, "diastolic_bp": 84, "heart_rate": 75, "fasting_glucose": 122, "hba1c": 6.3, "total_cholesterol": 202, "ldl_cholesterol": 121, "hdl_cholesterol": 47, "triglycerides": 170, "creatinine": 0.84, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.1, "clinical_notes": "Stable moderate glycemic elevation."},
            {"days_ago": 10, "bmi": 28.8, "systolic_bp": 129, "diastolic_bp": 82, "heart_rate": 73, "fasting_glucose": 121, "hba1c": 6.2, "total_cholesterol": 199, "ldl_cholesterol": 118, "hdl_cholesterol": 48, "triglycerides": 165, "creatinine": 0.83, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.1, "clinical_notes": "Diet/exercise counseling reinforced."},
        ],
    },
    {
        "external_code": "SYN-1004",
        "full_name": "Samuel Okafor (Synthetic)",
        "age": 69.0,
        "sex": 1,
        "smoking_status": 2,
        "family_history_cvd": 1,
        "family_history_diabetes": 0,
        "pregnancies": 0,
        "notes": "High cardiovascular risk profile (smoking, HTN, dyslipidemia).",
        "conditions": [
            {"condition_name": "Mixed Hyperlipidemia", "icd10_code": "E78.2", "status": "active"},
        ],
        "allergies": [
            {"allergen": "Sulfa Drugs", "reaction": "Rash", "severity": "mild"},
        ],
        "visits": [
            {"days_ago": 180, "bmi": 30.8, "systolic_bp": 156, "diastolic_bp": 94, "heart_rate": 84, "fasting_glucose": 108, "hba1c": 5.9, "total_cholesterol": 258, "ldl_cholesterol": 174, "hdl_cholesterol": 36, "triglycerides": 240, "creatinine": 1.24, "chest_pain_type": 1, "exercise_angina": 1, "st_depression": 1.6, "clinical_notes": "Exertional angina reported."},
            {"days_ago": 90, "bmi": 31.1, "systolic_bp": 160, "diastolic_bp": 96, "heart_rate": 86, "fasting_glucose": 111, "hba1c": 6.0, "total_cholesterol": 262, "ldl_cholesterol": 178, "hdl_cholesterol": 35, "triglycerides": 252, "creatinine": 1.28, "chest_pain_type": 1, "exercise_angina": 1, "st_depression": 1.8, "clinical_notes": "Persistent hypertension and elevated LDL."},
            {"days_ago": 5, "bmi": 31.4, "systolic_bp": 164, "diastolic_bp": 98, "heart_rate": 88, "fasting_glucose": 115, "hba1c": 6.1, "total_cholesterol": 266, "ldl_cholesterol": 182, "hdl_cholesterol": 34, "triglycerides": 260, "creatinine": 1.32, "chest_pain_type": 1, "exercise_angina": 1, "st_depression": 2.0, "clinical_notes": "Urgent cardiology review scheduled."},
        ],
    },
    {
        "external_code": "SYN-1005",
        "full_name": "Jordan Blake (Synthetic Data-Quality Case)",
        "age": 48.0,
        "sex": 1,
        "smoking_status": 0,
        "family_history_cvd": 0,
        "family_history_diabetes": 0,
        "pregnancies": 0,
        "notes": "Demonstrates fail-safe reliability gate with contradictory/missing intake vitals.",
        "conditions": [],
        "allergies": [],
        "visits": [
            {"days_ago": 3, "bmi": 26.0, "systolic_bp": 78, "diastolic_bp": 98, "heart_rate": None, "fasting_glucose": None, "hba1c": None, "total_cholesterol": None, "ldl_cholesterol": None, "hdl_cholesterol": None, "triglycerides": None, "creatinine": None, "chest_pain_type": 0, "exercise_angina": 0, "st_depression": 0.0, "clinical_notes": "Corrupted cuff reading (SBP < DBP) and incomplete lab panel."},
        ],
    },
]


def _seed_model_registry(db: Session) -> None:
    settings = get_settings()
    report_path = Path(settings.MODEL_DIR) / "evaluation_report.json"
    if not report_path.exists():
        return
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        return

    for disease, info in (report.get("models") or {}).items():
        ver_str = info.get("model_version")
        if not ver_str:
            continue
        mv = db.query(ModelVersion).filter(ModelVersion.version == ver_str).first()
        if mv is None:
            mv = ModelVersion(
                disease=disease,
                version=ver_str,
                algorithm="XGBoost + Sigmoid Calibration + MAPIE SplitConformal",
                artifact_path=f"{disease}_risk_bundle.joblib",
                status="approved",
                is_active=True,
                thresholds_json={"low_upper": 0.30, "medium_upper": 0.65, "screening": 0.30},
                training_dataset=f"{disease}_cohort.csv",
                notes="Seeded from trained evaluation_report.json",
                approved_at=datetime.now(timezone.utc),
            )
            db.add(mv)
            db.flush()

            m = info.get("metrics") or {}
            splits = info.get("splits") or {}
            db.add(
                ModelEvaluation(
                    model_version_id=mv.id,
                    dataset_name=f"{disease}_cohort.csv",
                    split_name="held_out_test",
                    sample_size=int(splits.get("test_rows", 0)),
                    auroc=m.get("auroc"),
                    auprc=m.get("auprc"),
                    sensitivity=m.get("recall"),
                    specificity=m.get("specificity"),
                    precision=m.get("precision"),
                    f1=m.get("f1"),
                    brier_score=m.get("brier_score"),
                    calibration_ece=m.get("calibration_ece"),
                    conformal_coverage=m.get("conformal_empirical_coverage"),
                    metrics_json=m,
                )
            )
    db.commit()


def seed_demo_data(db: Session) -> dict[str, int]:
    """Seed RBAC, default organization, development users, synthetic patients, models, and graph."""
    settings = get_settings()
    ensure_rbac_seeded(db)

    org = db.query(Organization).filter(Organization.code == "ORG-DEFAULT").first()
    if org is None:
        org = Organization(
            name="MediGraph Clinical Research Center",
            code="ORG-DEFAULT",
            org_type="hospital",
            country="IN",
        )
        db.add(org)
        db.flush()

    clinic = db.query(Clinic).filter(Clinic.code == "CLN-MAIN").first()
    if clinic is None:
        clinic = Clinic(
            organization_id=org.id,
            name="Cardiometabolic Outpatient Clinic",
            code="CLN-MAIN",
        )
        db.add(clinic)
        db.flush()

    for key, val, vtype, desc in [
        ("reliability_fail_safe_threshold", str(settings.RELIABILITY_FAIL_SAFE_THRESHOLD), "float", "Minimum data quality score required for automated prediction"),
        ("ood_zscore_threshold", str(settings.OOD_ZSCORE_THRESHOLD), "float", "Z-score threshold for out-of-distribution input alerts"),
        ("alert_dedup_enabled", "true", "bool", "Prevent duplicate open clinical alerts per patient/visit"),
    ]:
        if db.query(SystemSetting).filter(SystemSetting.key == key).first() is None:
            db.add(SystemSetting(key=key, value=val, value_type=vtype, description=desc))

    db.commit()

    users_created = 0
    doctor_user: User | None = None
    patient_user: User | None = None

    if settings.APP_ENV == "development":
        seed_accounts = [
            (settings.SEED_SUPERADMIN_EMAIL, settings.SEED_SUPERADMIN_PASSWORD, "super_admin", "Platform Super Admin", None, None),
            (settings.SEED_ADMIN_EMAIL, settings.SEED_ADMIN_PASSWORD, "admin", "System Clinical Admin", org.id, clinic.id),
            (settings.SEED_DOCTOR_EMAIL, settings.SEED_DOCTOR_PASSWORD, "doctor", "Dr. Maya Lin", org.id, clinic.id),
            (settings.SEED_RESEARCHER_EMAIL, settings.SEED_RESEARCHER_PASSWORD, "researcher", "Dr. Aravind Rao (Researcher)", org.id, None),
            (settings.SEED_PATIENT_EMAIL, settings.SEED_PATIENT_PASSWORD, "patient", "Elena Rostova (Portal Demo)", org.id, clinic.id),
        ]
        for email, pwd, role, name, o_id, c_id in seed_accounts:
            if email and pwd:
                existing_u = db.query(User).filter(User.email == email.lower()).first()
                if existing_u is None:
                    existing_u = User(
                        email=email.lower(),
                        full_name=name,
                        hashed_password=hash_password(pwd),
                        role=role,
                        organization_id=o_id,
                        clinic_id=c_id,
                    )
                    db.add(existing_u)
                    db.flush()
                    users_created += 1
                if role == "doctor":
                    doctor_user = existing_u
                elif role == "patient":
                    patient_user = existing_u
        db.commit()

    if doctor_user is None:
        doctor_user = db.query(User).filter(User.role == "doctor").first()

    patients_created = 0
    visits_created = 0
    today = date.today()

    for p_spec in DEMO_PATIENTS:
        existing = (
            db.query(Patient)
            .filter(Patient.external_code == p_spec["external_code"])
            .first()
        )
        if existing is not None:
            continue

        patient = Patient(
            external_code=p_spec["external_code"],
            mrn=p_spec["external_code"],
            full_name=p_spec["full_name"],
            age=p_spec["age"],
            sex=p_spec["sex"],
            smoking_status=p_spec["smoking_status"],
            family_history_cvd=p_spec["family_history_cvd"],
            family_history_diabetes=p_spec["family_history_diabetes"],
            pregnancies=p_spec["pregnancies"],
            notes=p_spec["notes"],
            organization_id=org.id,
            clinic_id=clinic.id,
            assigned_doctor_id=doctor_user.id if doctor_user else None,
            patient_user_id=(
                patient_user.id if patient_user and p_spec["external_code"] == "SYN-1001" else None
            ),
        )
        db.add(patient)
        db.flush()
        patients_created += 1

        if doctor_user:
            db.add(
                PatientAssignment(
                    patient_id=patient.id,
                    doctor_id=doctor_user.id,
                    is_primary=True,
                    is_active=True,
                )
            )

        for c_spec in p_spec.get("conditions", []):
            db.add(MedicalCondition(patient_id=patient.id, **c_spec))
        for a_spec in p_spec.get("allergies", []):
            db.add(Allergy(patient_id=patient.id, **a_spec))

        chronological: list[Visit] = []
        for v_spec in p_spec["visits"]:
            v_data = {k: val for k, val in v_spec.items() if k != "days_ago"}
            visit = Visit(
                patient_id=patient.id,
                doctor_id=doctor_user.id if doctor_user else None,
                visit_date=today - timedelta(days=int(v_spec["days_ago"])),
                **v_data,
            )
            db.add(visit)
            db.flush()
            chronological.append(visit)
            twin = build_digital_twin_snapshot(patient, chronological)
            visit.reliability_score = float(twin["reliability"]["score"])
            visit.digital_twin_json = twin
            visits_created += 1

        if chronological:
            last_twin = chronological[-1].digital_twin_json or {}
            evaluate_and_trigger_visit_alerts(
                db,
                patient=patient,
                visit_id=chronological[-1].id,
                reliability_dict=last_twin.get("reliability", {}),
                patterns_dict=last_twin.get("early_risk_patterns", {}),
            )

        db.commit()

    _seed_model_registry(db)
    graph_stats = get_graph_service().seed_neo4j_if_connected()
    logger.info(
        "Seeded users=%d patients=%d visits=%d graph_nodes=%s",
        users_created,
        patients_created,
        visits_created,
        graph_stats.get("nodes"),
    )
    return {
        "users_created": users_created,
        "patients_created": patients_created,
        "visits_created": visits_created,
        "graph_nodes": int(graph_stats.get("nodes", 0)),
    }
