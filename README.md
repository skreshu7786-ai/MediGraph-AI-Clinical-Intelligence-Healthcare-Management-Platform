<<<<<<< HEAD
# MediGraph AI – Clinical Intelligence & Healthcare Management Platform

> **Clinical Safety Notice:** *Decision support only. Not a diagnosis. A clinician makes the final decision. MediGraph AI never independently diagnoses patients, prescribes medications, or replaces qualified clinical judgment.*

## 1. Project Overview

MediGraph AI is an end-to-end, role-based clinical intelligence and healthcare management platform combining electronic patient records, longitudinal visit management with immutable revision history, reliability-gated dual-disease AI risk prediction (cardiovascular and diabetes/metabolic), temporal trend analysis, SHAP explainability, MAPIE conformal uncertainty & out-of-distribution (OOD) detection, counterfactual sensitivity exploration, a 200-node Neo4j clinical knowledge graph, Fairlearn subgroup auditing, early-warning clinical alerts, prospective outcome tracking, PDF/CSV reporting, HL7 FHIR R4 interoperability, and tamper-evident hash-chained audit logging.

## 2. Architecture

- **Frontend (`frontend/src/`):** React 18, Vite 6, Tailwind CSS, React Router v6, Recharts, Lucide React icons, centralized API client (`src/api/client.js`) with automatic refresh-token retry & WebSocket telemetry client, 5-language i18n (`en`, `te`, `hi`, `ta`, `ml`), and client-side clinical validation (`src/utils/validation.js`).
- **Backend (`backend/app/`):** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic migrations (`0001_initial_schema` -> `0006_monitoring_and_escalation`), versioned `/api/v1/*` REST + WebSocket APIs, JWT access + refresh tokens, `bcrypt` password hashing, RBAC (`super_admin`, `admin`, `doctor`, `researcher`, `patient`), strict organization-level and patient-level access isolation, EHR medications/prescriptions with allergy cross-check, appointments & secure messaging, staged lab OCR extraction + reference-range verification, real-time vital telemetry & alert escalation, rate limiting, and security headers.
- **Database:** PostgreSQL 16 (production via Docker Compose) and SQLite (local development and isolated Pytest suites).
- **AI & ML (`backend/ml/`):** XGBoost + Sigmoid `CalibratedClassifierCV` + `MAPIE` split-conformal prediction intervals + z-score OOD detector + `SHAP` `TreeExplainer` + `Fairlearn` `MetricFrame` with 95% Wilson confidence intervals and small-sample warnings.
- **Knowledge Graph (`graph/`):** Neo4j 5.24 Cypher graph (`seed_graph.cypher`, 200 nodes) with deterministic in-memory NetworkX fallback when Neo4j is not connected.

## 3. Technologies

- **Backend:** Python 3.11, FastAPI 0.115.6, WebSockets 16.1+, SQLAlchemy 2.0.36, Alembic, Pydantic 2.10+, ReportLab, PyPDF, PyMuPDF, Pillow, PyTesseract, Pandas, NumPy, Scikit-learn 1.6.0, XGBoost 3.2.0, SHAP 0.51.0, MAPIE 1.3.0, Fairlearn 0.12.0, Neo4j driver, Pytest.
- **Frontend:** Node.js, React 18.3, Vite 6, Tailwind CSS 3.4, Recharts 2.15, Lucide React.
- **Infrastructure:** Docker, Docker Compose, PostgreSQL 16, Neo4j 5.24, Nginx reverse proxy.

## 4. Prerequisites

- Python 3.11+
- Node.js 20+ and npm
- Docker & Docker Compose (optional, for containerized PostgreSQL/Neo4j/Nginx deployment)

## 5. Installation

```bash
# Backend dependencies
cd backend
pip install -r requirements.txt

# Frontend dependencies
cd ../frontend
npm install
```

## 6. Environment Configuration

```bash
cp .env.example .env
```
Edit `.env` and set strong values for `JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `NEO4J_PASSWORD`, and (for local development seeding only) `SEED_*_PASSWORD` variables. Set `ALLOW_PUBLIC_REGISTRATION=false` in controlled clinical environments.

## 7. Database Setup

- **PostgreSQL (Production):** Configured automatically by `docker-compose.yml` via `DATABASE_URL=postgresql+psycopg2://...`.
- **SQLite (Local Development):** When `DATABASE_URL` is unset, defaults to `backend/medigraph_dev.db`.

## 8. Migration Commands

```bash
cd backend
alembic upgrade head
```
To create a new migration after model changes:
```bash
alembic revision --autogenerate -m "describe_change"
```

## 9. Backend Startup

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Health check: `GET http://localhost:8000/api/v1/health`

## 10. Frontend Startup

```bash
cd frontend
npm run dev
```
Production build:
```bash
npm run build
```

## 11. ML Model Setup

Prepare datasets and train calibrated, conformalized models:
```bash
python data/prepare_data.py
cd backend
python -m ml.train
```
This writes `backend/models/cardiovascular_risk_bundle.joblib`, `backend/models/diabetes_risk_bundle.joblib`, and `backend/models/evaluation_report.json`.

## 12. Testing

```bash
# Backend unit, integration, and security tests
cd backend
pytest -v

# Frontend validation unit tests
cd ../frontend
npm test
```

## 13. Docker Deployment & Backup/Restore

```bash
# Development stack (Postgres + Neo4j + FastAPI + Vite)
docker compose up --build

# Production stack with Nginx TLS reverse proxy (place certs in deploy/certs/)
docker compose --profile production up -d --build
```
Backup & restore PostgreSQL:
```bash
./deploy/backup_postgres.sh ./backups
./deploy/restore_postgres.sh ./backups/medigraph_YYYYMMDD_HHMMSS.dump
```

## 14. API Documentation

Interactive OpenAPI documentation is served at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

Canonical versioned routes live under `/api/v1/`:
`/api/v1/auth`, `/api/v1/users`, `/api/v1/organizations`, `/api/v1/patients`, `/api/v1/visits`, `/api/v1/vitals`, `/api/v1/laboratory`, `/api/v1/predictions`, `/api/v1/explanations`, `/api/v1/reliability`, `/api/v1/temporal`, `/api/v1/knowledge-graph`, `/api/v1/alerts`, `/api/v1/audit`, `/api/v1/outcomes`, `/api/v1/fairness`, `/api/v1/reports`, `/api/v1/fhir`, `/api/v1/portal`, `/api/v1/research`, `/api/v1/admin`, `/api/v1/dashboard`.

## 15. Security Instructions

- Never commit `.env` or real secrets; rotate `JWT_SECRET_KEY` per environment.
- Public registration is restricted to non-privileged roles (`doctor`, `patient`) and can be disabled via `ALLOW_PUBLIC_REGISTRATION=false`.
- Account lockout triggers after 5 consecutive failed logins (`423 Locked`).
- All clinical actions, logins, document downloads, and consent updates are appended to a SHA-256 hash-chained `audit_events` ledger verifiable via `GET /api/v1/admin/security-events`.
- Always deploy behind HTTPS (`deploy/nginx.conf`) in non-local environments.

## 16. Troubleshooting

- **PowerShell `npm.ps1` execution policy error on Windows:** Use `npm.cmd` instead of `npm` in PowerShell, or run from Command Prompt (`cmd`).
- **503 Model Bundle Missing:** Run `python -m ml.train` inside `backend/` so `.joblib` artifacts exist in `MODEL_DIR`.
- **Neo4j offline:** The knowledge graph service automatically falls back to parsing `graph/seed_graph.cypher` into NetworkX so graph search and 1–3 hop traversal continue working locally.

## 17. Known Limitations

- **Clinical Validation:** Trained models use harmonized open public datasets (UCI Heart Disease, Pima Indians Diabetes) combined with deterministic synthetic longitudinal visits (`seed=42`). Independent validation on local, institutionally governed clinical cohorts and qualified clinical review are required before any real-world clinical care deployment.
- **Legal/Regulatory Compliance:** Privacy controls (consent tracking, RBAC, org isolation, hash-chained audit logs, soft-deactivation) are implemented as technical safeguards, but formal compliance with Indian DPDP Act, ABDM, or HIPAA requires an independent legal, organizational, and infrastructure assessment.
- **ABDM Integration:** Live ABDM sandbox/production API integration is not included; HL7 FHIR R4 resource export endpoints are provided for interoperability preparation.
- **File Malware Scanning:** Document uploads enforce extension allowlists, MIME checks, size caps, PDF header checks, and executable/script magic-byte rejection; enterprise deployments should pair this with an external ClamAV or cloud AV scanner.
- **OCR:** Automated OCR extraction is not enabled; documents are stored securely for clinician review and download.
=======
# MediGraph-AI-Clinical-Intelligence-Healthcare-Management-Platform
MediGraph AI – Clinical Intelligence &amp; Healthcare Management Platform
>>>>>>> 9d1ecbe44d082b4a4899e60c5f02e2cba486b3a4
