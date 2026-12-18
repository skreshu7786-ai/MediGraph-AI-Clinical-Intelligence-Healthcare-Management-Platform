"""Import patient and longitudinal visit data from `datasets/patient_data.csv` into SQLAlchemy DB."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.orgs.models import Organization
from app.patients.models import Patient
from app.visits.models import Visit
from app.visits.twin import build_digital_twin_snapshot


def _opt_float(val) -> float | None:
    if pd.isna(val) or val == "":
        return None
    return float(val)


def _opt_int(val, default: int = 0) -> int:
    if pd.isna(val) or val == "":
        return default
    return int(float(val))


def import_csv_dataset(
    csv_path: Path,
    *,
    limit: int | None = None,
    dry_run: bool = False,
) -> dict[str, int]:
    """Load `patient_data.csv` and idempotently insert Patients and Visits."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    if limit is not None and limit > 0:
        df = df.head(limit)

    with engine.connect() as connection:
        db_name = connection.execute(
            text("SELECT current_database()" if engine.dialect.name == "postgresql" else "SELECT 1")
        ).scalar()
        print(f"Database connection successful! dialect={engine.dialect.name} db={db_name}")

    if dry_run:
        unique_patients = int(df["patient_id"].nunique())
        print(f"[DRY RUN] Rows={len(df)}, unique_patients={unique_patients}")
        return {"patients_created": 0, "visits_created": 0}

    db = SessionLocal()
    patients_created = 0
    visits_created = 0
    try:
        default_org = db.query(Organization).filter(Organization.code == "ORG-DEFAULT").first()
        org_id = default_org.id if default_org else None

        grouped = df.groupby("patient_id", sort=False)
        today = date.today()

        for ext_code, grp in grouped:
            ext_str = str(ext_code).strip()
            patient = db.query(Patient).filter(Patient.external_code == ext_str).first()
            first_row = grp.iloc[0]

            if patient is None:
                patient = Patient(
                    external_code=ext_str,
                    mrn=ext_str,
                    full_name=f"Cohort Patient {ext_str}",
                    age=float(first_row.get("age", 50.0)),
                    sex=_opt_int(first_row.get("sex"), 0),
                    smoking_status=_opt_int(first_row.get("smoking_status"), 0),
                    family_history_cvd=_opt_int(first_row.get("family_history_cvd"), 0),
                    family_history_diabetes=_opt_int(first_row.get("family_history_diabetes"), 0),
                    pregnancies=_opt_int(first_row.get("pregnancies"), 0),
                    notes=f"Imported from {first_row.get('source', 'dataset')}",
                    organization_id=org_id,
                )
                db.add(patient)
                db.flush()
                patients_created += 1

            chronological: list[Visit] = list(patient.visits)
            existing_dates = {str(v.visit_date) for v in chronological}

            grp_sorted = grp.sort_values("visit_index")
            for idx, (_, row) in enumerate(grp_sorted.iterrows()):
                raw_date = row.get("visit_date")
                if pd.notna(raw_date) and str(raw_date).strip():
                    v_date = date.fromisoformat(str(raw_date).strip()[:10])
                else:
                    v_date = today - timedelta(days=(len(grp_sorted) - idx) * 30)

                if str(v_date) in existing_dates:
                    continue

                visit = Visit(
                    patient_id=patient.id,
                    visit_date=v_date,
                    bmi=_opt_float(row.get("bmi")),
                    systolic_bp=_opt_float(row.get("systolic_bp")),
                    diastolic_bp=_opt_float(row.get("diastolic_bp")),
                    heart_rate=_opt_float(row.get("heart_rate")),
                    fasting_glucose=_opt_float(row.get("fasting_glucose")),
                    hba1c=_opt_float(row.get("hba1c")),
                    total_cholesterol=_opt_float(row.get("total_cholesterol")),
                    ldl_cholesterol=_opt_float(row.get("ldl_cholesterol")),
                    hdl_cholesterol=_opt_float(row.get("hdl_cholesterol")),
                    triglycerides=_opt_float(row.get("triglycerides")),
                    creatinine=_opt_float(row.get("creatinine")),
                    insulin=_opt_float(row.get("insulin")),
                    chest_pain_type=_opt_int(row.get("chest_pain_type"), 0),
                    exercise_angina=_opt_int(row.get("exercise_angina"), 0),
                    st_depression=float(_opt_float(row.get("st_depression")) or 0.0),
                    clinical_notes=f"Imported visit #{_opt_int(row.get('visit_index'), idx + 1)}",
                )
                db.add(visit)
                db.flush()
                chronological.append(visit)
                existing_dates.add(str(v_date))
                twin = build_digital_twin_snapshot(patient, chronological)
                visit.reliability_score = float(twin["reliability"]["score"])
                visit.digital_twin_json = twin
                visits_created += 1

        db.commit()
    finally:
        db.close()

    print(f"Import complete: patients_created={patients_created}, visits_created={visits_created}")
    return {"patients_created": patients_created, "visits_created": visits_created}


def main() -> None:
    parser = argparse.ArgumentParser(description="Import patient_data.csv into MediGraph database.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path(__file__).resolve().parent / "datasets" / "patient_data.csv",
    )
    parser.add_argument("--limit", type=int, default=None, help="Optional max rows to import")
    parser.add_argument("--dry-run", action="store_true", help="Validate connection and CSV without writing")
    args = parser.parse_args()
    settings = get_settings()
    print(f"Using configured database backend: {settings.DATABASE_URL.split('@')[-1]}")
    import_csv_dataset(args.csv, limit=args.limit, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
