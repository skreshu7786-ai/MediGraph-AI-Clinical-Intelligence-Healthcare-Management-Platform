"""Integration tests for Auth, Patients, Visits/Twin, Predict, Graph, Audit, and Fairness."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Configure isolated SQLite test database before importing app modules
TEST_DB_PATH = Path(__file__).resolve().parent / "test_medigraph.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "pytest-ephemeral-secret-key-not-for-prod"

from app.core.database import Base, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402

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
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _auth_headers(client: TestClient, email: str = "doctor.test@medigraph.local", role: str = "doctor") -> dict[str, str]:
    reg = client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "Dr. Test Clinician",
            "password": "TestPassword123!",
            "role": role,
        },
    )
    if reg.status_code == 201:
        token = reg.json()["access_token"]
    else:
        login = client.post(
            "/auth/login",
            json={"email": email, "password": "TestPassword123!"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_includes_disclaimer(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert "Not a diagnosis" in resp.json()["disclaimer"]


def test_end_to_end_patient_visits_predict_graph_and_audit(client: TestClient) -> None:
    headers = _auth_headers(client)

    # 1. Create synthetic patient
    p_resp = client.post(
        "/patients",
        headers=headers,
        json={
            "external_code": "SYN-TEST-001",
            "full_name": "Test Synthetic Patient",
            "age": 60,
            "sex": 1,
            "smoking_status": 1,
            "family_history_cvd": 1,
            "family_history_diabetes": 1,
            "pregnancies": 0,
        },
    )
    assert p_resp.status_code == 201
    patient_id = p_resp.json()["id"]

    # 2. Record 3 worsening visits
    visit_ids = []
    for idx, (sbp, glu, a1c, hdl) in enumerate(
        [(128, 102, 5.8, 52), (138, 118, 6.2, 47), (150, 134, 6.7, 42)]
    ):
        v_resp = client.post(
            f"/patients/{patient_id}/visits",
            headers=headers,
            json={
                "visit_date": f"2026-0{idx + 1}-15",
                "bmi": 29.0 + idx * 0.5,
                "systolic_bp": sbp,
                "diastolic_bp": 84 + idx * 3,
                "heart_rate": 74 + idx * 3,
                "fasting_glucose": glu,
                "hba1c": a1c,
                "total_cholesterol": 215 + idx * 10,
                "ldl_cholesterol": 135 + idx * 8,
                "hdl_cholesterol": hdl,
                "triglycerides": 175 + idx * 15,
                "creatinine": 0.95,
                "chest_pain_type": 0,
                "exercise_angina": 0,
                "st_depression": 0.3,
            },
        )
        assert v_resp.status_code == 201
        visit_ids.append(v_resp.json()["id"])

    # 3. Digital Twin Diff between visit 1 and visit 3
    diff_resp = client.get(
        f"/patients/{patient_id}/visits/twin/diff",
        headers=headers,
        params={"from_visit_id": visit_ids[0], "to_visit_id": visit_ids[2]},
    )
    assert diff_resp.status_code == 200
    assert diff_resp.json()["changed_field_count"] >= 5

    # 4. Run /predict on patient (triggers early warning + SHAP + MAPIE + counterfactuals + graph)
    pred_resp = client.post(
        "/predict",
        headers=headers,
        json={"patient_id": patient_id, "graph_hops": 2},
    )
    assert pred_resp.status_code == 200
    data = pred_resp.json()
    assert data["status"] == "completed"
    assert "Not a diagnosis" in data["disclaimer"]
    assert data["reliability"]["score"] == 100.0
    assert data["early_risk_patterns"]["early_warning_triggered"] is True
    assert data["early_risk_patterns"]["worsening_count"] >= 3
    assert data["predictions"]["cardiovascular"]["risk_tier"] in {"Low", "Medium", "High"}
    assert len(data["explanations"]["cardiovascular"]["top_contributions"]) >= 5
    assert len(data["counterfactuals"]["cardiovascular"]["sweeps"]) >= 3
    assert len(data["knowledge_graph"]["edges"]) >= 1
    audit_id = data["audit_id"]

    # 5. Fail-safe test: contradictory blood pressure (systolic < diastolic)
    bad_pred = client.post(
        "/predict",
        headers=headers,
        json={
            "clinical_inputs": {
                "age": 55,
                "sex": 1,
                "systolic_bp": 70,
                "diastolic_bp": 95,
                "heart_rate": 72,
                "bmi": 25.0,
                "fasting_glucose": 95,
            }
        },
    )
    assert bad_pred.status_code == 200
    bad_data = bad_pred.json()
    assert bad_data["status"] == "low_reliability_warning"
    assert bad_data["predictions"] is None
    assert bad_data["reliability"]["critical_contradiction"] is True

    # 6. Submit clinician feedback on audit
    fb_resp = client.post(
        f"/audit/{audit_id}/feedback",
        headers=headers,
        json={
            "agreement": "agree",
            "clinical_notes": "Confirmed upward BP and HbA1c trend.",
            "observed_outcome": "Follow-up ordered",
        },
    )
    assert fb_resp.status_code == 201
    assert fb_resp.json()["agreement"] == "agree"

    # 7. Graph stats (~200 nodes) & 3-hop traversal
    stats_resp = client.get("/graph/stats", headers=headers)
    assert stats_resp.status_code == 200
    assert stats_resp.json()["total_nodes"] == 200

    trav_resp = client.get(
        "/graph/traverse",
        headers=headers,
        params=[("feature_keys", "systolic_bp"), ("hops", 3)],
    )
    assert trav_resp.status_code == 200
    assert all("citation" in e and "confidence" in e for e in trav_resp.json()["edges"])

    # 8. Fairness & Evaluation report
    fair_resp = client.get("/fairness/report", headers=headers)
    assert fair_resp.status_code == 200
    assert "auroc" in fair_resp.json()["models"]["cardiovascular"]["metrics"]
    assert "by_sex" in fair_resp.json()["models"]["cardiovascular"]["fairness"]
