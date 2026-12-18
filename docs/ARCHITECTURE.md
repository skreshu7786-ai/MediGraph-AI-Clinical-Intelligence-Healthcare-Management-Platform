# MediGraph AI – Architecture Documentation

## System Layers

1. **Presentation Layer (`frontend/src/`)**
   - Role-based SPA routing (`super_admin`, `admin`, `doctor`, `researcher`, `patient`) with 5-language i18n (`en`, `te`, `hi`, `ta`, `ml`).
   - Centralized fetch wrapper (`api/client.js`) with automatic JWT access/refresh token rotation, blob downloads, and WebSocket live vital telemetry (`/monitoring/ws/{patient_id}`).
   - Interactive clinical charts (Recharts) for longitudinal vitals, live telemetry, population biomarker trends, SHAP attributions, counterfactual sweeps, calibration curves, data drift, and subgroup fairness.

2. **API & Security Layer (`backend/app/`)**
   - FastAPI application with security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store` on `/api`), sliding-window rate limiter, production `JWT_SECRET_KEY` safety validation, and versioned `/api/v1` routers.
   - Multi-tenant authorization (`verify_patient_access` & `scope_patient_query`): enforces strict organization isolation, care-team doctor assignment, and HL7 FHIR R4 resource authorization (`Patient`, `Encounter`, `Observation`, `Condition`, `MedicationRequest`, `DiagnosticReport`, `Practitioner`, `AuditEvent`).
   - Tamper-evident hash-chained `AuditEvent` service (`app/audit/service.py`).

3. **Persistence & Migrations (`backend/alembic/`)**
   - Normalized schema managed safely via Alembic (`0001_initial_schema` -> `0002_enterprise_clinical` -> `0003_medications` -> `0004_communications` -> `0005_lab_extractions` -> `0006_monitoring_and_escalation`), including `medications`, `appointments`, `secure_messages`, `lab_extractions`, `vital_telemetry`, and `monitoring_thresholds`.

4. **ML, Explainability, Drift & Knowledge Graph Layer (`backend/ml/`, `graph/`)**
   - `ml/reliability.py`: 0–100 clinical data quality gate.
   - `ml/temporal.py`: longitudinal slopes, rolling means, and variability.
   - `ml/patterns.py`: consecutive multi-indicator deterioration detector.
   - `ml/uncertainty.py`: calibrated probabilities, MAPIE conformal sets, OOD detection.
   - `ml/drift.py`: cohort feature drift detection vs persisted training baselines.
   - `ml/explain.py`: SHAP `TreeExplainer` per-prediction feature attributions.
   - `ml/fairness.py`: Fairlearn `MetricFrame`, specificity/FPR/FNR, 95% Wilson CIs, small-sample warnings.
   - `app/core/neo4j_client.py`: Neo4j Cypher driver with NetworkX fallback over `graph/seed_graph.cypher`.
