# Architectural & Engineering Decisions (`docs/DECISIONS.md`)

This document records design choices made when requirements allowed multiple valid interpretations.

## 1. Repository Root Layout
- **Decision:** Scaffold the entire application under `medigraph/` inside the workspace root (`c:\Users\skres\chalapathi\medigraph\`), matching the requested folder hierarchy (`backend/`, `frontend/`, `data/`, `graph/`, `docs/`, `docker-compose.yml`, `.env.example`, `README.md`).
- **Rationale:** Keeps the root unambiguous and ready for containerized or standalone deployment.

## 2. Dual-Disease Prediction + Harmonized Multi-Visit Cohort
- **Decision:** Train two distinct calibrated risk models (`cardiovascular` and `diabetes`) plus an aggregate clinical risk tier (`Low < 0.30`, `Medium 0.30–0.65`, `High >= 0.65`).
- **Rationale:** UCI Heart Disease (cardiovascular) and Pima Indians Diabetes (metabolic) are cross-sectional single-visit datasets. To support Module 01 (Temporal Health Intelligence: slope, rolling mean, variability across visits) and Module 07 (Early Risk Pattern Detection across 3+ consecutive visits) genuinely in model training as well as inference, we harmonize core clinical features and combine the open cohorts with a deterministic Synthea-style multi-visit longitudinal cohort (`data/synthetic/`).

## 3. Data Acquisition & Offline Reproducibility
- **Decision:** Fetch UCI Heart Disease and Pima Indians Diabetes from canonical open sources (`archive.ics.uci.edu` / OpenML) via `data/prepare_data.py`, and retain checksummed/schema-validated processed outputs plus a deterministic synthetic cohort generator (`seed=42`). If a build environment blocks outbound network access, the pipeline documents whether open data was downloaded or requires network-enabled fetch; no real patient data is ever stored or invented.

## 4. Fail-Safe Data Reliability Gate (Module 04)
- **Decision:** Score visit data from `0` to `100` using explicit deductions for missing required/core vitals & labs, physiological contradictions (e.g., `systolic_bp <= diastolic_bp`), and out-of-range measurements.
- **Behavior:** If `reliability_score < 50` or a critical contradiction exists, `/predict` fails safe by returning `status: "low_reliability_warning"` without silently producing a clinical risk score, unless the caller explicitly sends `force_predict=true` (in which case warnings remain prominently attached).

## 5. Prediction Uncertainty & Out-of-Distribution (Module 05)
- **Decision:** Wrap base XGBoost classifiers with isotonic/sigmoid probability calibration (`CalibratedClassifierCV`) and `MAPIE` split-conformal prediction sets (`confidence_level=0.90`). Out-of-distribution (OOD) status is flagged when standardized feature z-scores exceed `3.5` on `>= 2` features or max `|z| > 5.0` relative to training distribution statistics.

## 6. Counterfactual Intelligence Framing (Module 03)
- **Decision:** Implement a deterministic physiological sensitivity sweep (varying one modifiable or observed clinical measurement across a realistic range while holding other twin values constant, plus nearest-feasible multi-feature shift via DiCE/custom search).
- **Safety Framing:** Always labeled as *"Model behavior / sensitivity exploration — not treatment advice."*

## 7. Patient Digital Health Twin (Module 06)
- **Decision:** Store a structured JSON snapshot (`digital_twin_json`) on each `Visit` record containing demographics, vitals, labs, derived temporal metrics, and active risk state. Diff endpoints compute field-level deltas between any two visits, and the UI offers an interactive editable what-if twin state that runs `/predict` without mutating persisted visit history.

## 8. Neo4j Knowledge Graph & Provenance (Modules 02 & 09)
- **Decision:** Seed a curated ~200-node clinical knowledge graph (`Condition`, `Biomarker`, `RiskFactor`, `Symptom`, `Pathway`, `Guideline`, `InterventionConcept`) where every edge carries `source`, `citation`, `evidence_level`, and `confidence`. Support Cypher traversals of depth 1–3 hops from patient biomarkers/conditions.
- **Fallback for Local Tests:** When running automated unit tests without a live Neo4j container, the Neo4j client cleanly returns a structured service error in strict mode or can be exercised against the in-memory/mocked driver in `tests/`. Production and Docker Compose always connect to live Neo4j.

## 9. Append-Only Decision Audit & Feedback Loop (Module 10)
- **Decision:** `prediction_audits` rows are append-only (no `UPDATE`/`DELETE` endpoints exposed). Clinician feedback (`agree`, `disagree`, `uncertain`, clinical note, observed outcome) is written to an append-only `clinician_feedback` table linked by `audit_id`.

## 10. Fairness Auditing (Module 08)
- **Decision:** Use `fairlearn.metrics.MetricFrame` over held-out evaluation splits segmented by `sex` (`Female`, `Male`) and `age_band` (`<45`, `45-64`, `65+`), reporting recall (sensitivity), false-negative rate (FNR), precision, selection rate, and per-group calibration error.
