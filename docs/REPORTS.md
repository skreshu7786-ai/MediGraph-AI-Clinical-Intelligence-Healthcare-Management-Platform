# MediGraph AI – Engineering, Verification & Clinical Limitations Reports

## 1. Error Correction Report
- **Privilege Escalation Fix (`POST /api/v1/auth/register`):** Previously allowed any unauthenticated user to self-register as `"admin"`. Restricted public registration to `"doctor"` or `"patient"` only; `"admin"` and `"super_admin"` provisioning requires authenticated admin/super_admin access via `/api/v1/users`.
- **Cross-User & Cross-Organization Isolation:** Added `organization_id`, `clinic_id`, `assigned_doctor_id`, `PatientAssignment`, `scope_patient_query`, and `verify_patient_access` across patient, visit, prediction, alert, audit, outcome, report, and FHIR endpoints.
- **ML Artifact Version Mismatch:** Previously serialized `.joblib` bundles caused `InconsistentVersionWarning` (`1.9.0` vs `1.6.0`). Re-trained models cleanly under `scikit-learn 1.6.0`, `xgboost 3.2.0`, `shap 0.51.0`, `mapie 1.3.0`, and `fairlearn 0.12.0`.
- **Silent Historical Overwrite Prevention:** Added `VisitRevision` immutable change tracking requiring `change_reason` on `PATCH /patients/{id}/visits/{visit_id}` and replaced hard patient deletion with soft-deactivation (`is_active=false`, `deactivated_at`, `deactivation_reason`).
- **Alembic Migration Alignment:** Added `render_as_batch=True` in `alembic/env.py` and created `0002_enterprise_clinical_platform.py` so migrations execute cleanly on both SQLite and PostgreSQL.

## 2. Feature Implementation Report
- **Authentication & Security:** JWT access + rotating refresh tokens, server-side `UserSession` revocation on logout, login attempt logging, 5-attempt account lockout (`423 Locked`), password reset request/confirm, password change, rate limiting, security headers, and SHA-256 hash-chained `audit_events`.
- **Clinical Workflows:** Full patient profiles (MRN, DOB, contacts, conditions, allergies, consent), longitudinal visits with vitals (BP, HR, RR, Temp, SpO2, Height/Weight auto-BMI) and labs, immutable visit revisions, Digital Twin What-If & Visit Diff, deduplicated clinical alerts (acknowledge/resolve/comment/history), prospective clinical outcome tracking (excluding pending/lost follow-ups from negative counts), ReportLab PDF summaries, CSV exports, secure document uploads, and HL7 FHIR R4 bundles.
- **Role-Specific Experiences:** Separate navigation and route protection for `super_admin`, `admin`, `doctor`, `researcher` (strictly de-identified cohort), and `patient` (self-service portal & consent preferences).

## 3. Test Execution Report
- **Backend (`pytest -v`):** 24/24 tests passed (`test_api_integration.py`, `test_enterprise_platform.py`, `test_ml_advanced.py`, `test_patterns.py`, `test_reliability.py`, `test_temporal.py`), covering empty DB dashboard, auth/lockout/refresh/logout/reset, privilege escalation block, cross-user & cross-org isolation, SQL-injection resilience, visit revisions, alerts lifecycle, predictions & 503 missing-model handling, outcomes, malicious upload rejection & PDF verification, FHIR R4 resources, hash-chain verification, and patient portal consent.
- **Frontend (`npm test` & `npm run build`):** 4/4 validation unit tests passed (`node --test tests/*.test.mjs`) and Vite production bundle built cleanly (`dist/`).
- **Live Full-Stack E2E Probe:** Verified live Uvicorn (`0001 -> 0002` Alembic DB migration + seeded 5 patients, 4 alerts, 200 KG nodes) + live Vite preview server (`200 OK`).

## 4. Security Review Report
- **Implemented:** Bcrypt password hashing (`rounds=12`), JWT `jti` session revocation, refresh token SHA-256 hashing, lockout after 5 failed logins, organization & doctor assignment isolation, researcher PII stripping, executable magic-byte blocking on uploads, parameterized SQLAlchemy queries, security headers, and hash-chained `AuditEvent` integrity verification.
- **Deployment Requirements:** TLS termination (`deploy/nginx.conf`), strong `JWT_SECRET_KEY`, `ALLOW_PUBLIC_REGISTRATION=false` in clinical deployments, and external AV scanning (e.g., ClamAV) for uploaded documents.

## 5. Clinical Validation Limitations Report
- Models are trained on open research benchmarks (UCI Heart Disease, Pima Indians Diabetes) harmonized with deterministic synthetic longitudinal visits (`data/synthetic/synthea_longitudinal_visits.csv`).
- **Not Cleared for Autonomous Clinical Use:** Performance metrics (AUROC/calibration/fairness) reflect historical/synthetic evaluation splits only. Real-world patient care deployment requires prospective, multi-site validation on representative local clinical data, IRB/ethics governance, regulatory clearance, and ongoing drift monitoring.
- **Fairness Caveat:** Subgroup fairness metrics (with 95% Wilson CIs and `n < 30` warnings) measure parity on the evaluated test split and do not prove absence of bias in target clinical populations.
