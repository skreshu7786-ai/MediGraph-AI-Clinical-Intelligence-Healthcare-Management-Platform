"""Data preparation and Synthea-style multi-visit cohort generator for MediGraph AI.

Downloads open benchmark datasets (UCI Heart Disease & Pima Indians Diabetes)
into `data/raw/`, generates a deterministic Synthea-style multi-visit synthetic
cohort in `data/synthetic/`, and produces harmonized temporal-enabled training
datasets in `data/processed/`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("medigraph.data")

ROOT_DIR = Path(__file__).resolve().parent
RAW_DIR = ROOT_DIR / "raw"
SYNTHETIC_DIR = ROOT_DIR / "synthetic"
PROCESSED_DIR = ROOT_DIR / "processed"

UCI_HEART_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/"
    "heart-disease/processed.cleveland.data"
)
PIMA_DIABETES_URL = (
    "https://raw.githubusercontent.com/jbrownlee/Datasets/master/"
    "pima-indians-diabetes.data.csv"
)

UCI_HEART_COLUMNS = [
    "age",
    "sex",
    "cp",
    "trestbps",
    "chol",
    "fbs",
    "restecg",
    "thalach",
    "exang",
    "oldpeak",
    "slope",
    "ca",
    "thal",
    "num",
]

PIMA_COLUMNS = [
    "pregnancies",
    "glucose",
    "blood_pressure",
    "skin_thickness",
    "insulin",
    "bmi",
    "diabetes_pedigree",
    "age",
    "outcome",
]

TRACKED_TEMPORAL_COLS = [
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "bmi",
    "fasting_glucose",
    "hba1c",
    "ldl_cholesterol",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _download_file(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 100:
        logger.info("Using cached raw file: %s", dest)
        return True
    try:
        logger.info("Downloading %s -> %s", url, dest)
        req = urllib.request.Request(url, headers={"User-Agent": "MediGraph-AI/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            content = resp.read()
        dest.write_bytes(content)
        return True
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("Could not download %s (%s).", url, exc)
        return False


def load_or_fetch_uci_heart() -> tuple[pd.DataFrame, str]:
    """Load UCI Cleveland Heart Disease dataset from raw cache or open URL."""
    dest = RAW_DIR / "uci_heart_cleveland.csv"
    downloaded = _download_file(UCI_HEART_URL, dest)
    if downloaded and dest.exists():
        df = pd.read_csv(dest, names=UCI_HEART_COLUMNS, na_values="?")
        source = "uci_cleveland_open_url"
    else:
        # Try OpenML via scikit-learn if available
        try:
            from sklearn.datasets import fetch_openml

            bunch = fetch_openml(data_id=43682, as_frame=True, parser="auto")
            df = bunch.frame.copy()
            dest.write_text(df.to_csv(index=False))
            source = "openml_heart"
        except Exception:
            logger.warning(
                "OpenML/UCI network unavailable; synthesizing UCI-schema benchmark sample."
            )
            df = _synthesize_uci_heart_fallback(seed=101, n_rows=303)
            df.to_csv(dest, index=False)
            source = "synthetic_uci_schema_offline_fallback"
    return _harmonize_uci_heart(df), source


def _synthesize_uci_heart_fallback(seed: int, n_rows: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    age = rng.normal(54.4, 9.0, n_rows).clip(29, 77).round(0)
    sex = rng.binomial(1, 0.68, n_rows)
    cp = rng.choice([1, 2, 3, 4], size=n_rows, p=[0.08, 0.16, 0.28, 0.48])
    trestbps = rng.normal(131.6, 17.5, n_rows).clip(94, 200).round(0)
    chol = rng.normal(246.7, 51.8, n_rows).clip(126, 450).round(0)
    fbs = rng.binomial(1, 0.15, n_rows)
    restecg = rng.choice([0, 1, 2], size=n_rows, p=[0.50, 0.02, 0.48])
    thalach = (205 - 0.85 * age + rng.normal(0, 18, n_rows)).clip(71, 202).round(0)
    exang = rng.binomial(1, 0.33, n_rows)
    oldpeak = np.abs(rng.normal(1.0, 1.1, n_rows)).clip(0, 6.2).round(1)
    slope = rng.choice([1, 2, 3], size=n_rows, p=[0.47, 0.46, 0.07])
    ca = rng.choice([0, 1, 2, 3], size=n_rows, p=[0.58, 0.22, 0.13, 0.07])
    thal = rng.choice([3, 6, 7], size=n_rows, p=[0.55, 0.06, 0.39])
    logit = (
        -3.2
        + 0.04 * (age - 50)
        + 0.65 * sex
        + 0.018 * (trestbps - 125)
        + 0.008 * (chol - 220)
        + 0.9 * exang
        + 0.55 * oldpeak
        + 0.5 * (cp == 4).astype(float)
        + 0.7 * (ca > 0).astype(float)
    )
    prob = 1 / (1 + np.exp(-logit))
    num = rng.binomial(1, prob)
    return pd.DataFrame(
        {
            "age": age,
            "sex": sex,
            "cp": cp,
            "trestbps": trestbps,
            "chol": chol,
            "fbs": fbs,
            "restecg": restecg,
            "thalach": thalach,
            "exang": exang,
            "oldpeak": oldpeak,
            "slope": slope,
            "ca": ca,
            "thal": thal,
            "num": num,
        }
    )


def _harmonize_uci_heart(df: pd.DataFrame) -> pd.DataFrame:
    """Map UCI Cleveland columns into MediGraph's canonical feature schema."""
    out = pd.DataFrame()
    out["patient_id"] = [f"UCI-{i:04d}" for i in range(len(df))]
    out["visit_index"] = 1
    out["source"] = "uci_heart"
    out["age"] = pd.to_numeric(df["age"], errors="coerce")
    out["sex"] = pd.to_numeric(df["sex"], errors="coerce").fillna(1).astype(int)
    out["systolic_bp"] = pd.to_numeric(df["trestbps"], errors="coerce")
    out["diastolic_bp"] = (out["systolic_bp"] * 0.62).round(1)
    out["heart_rate"] = np.clip(220 - out["age"] - pd.to_numeric(df["thalach"], errors="coerce") * 0.3 + 50, 52, 130).round(1)
    out["total_cholesterol"] = pd.to_numeric(df["chol"], errors="coerce")
    out["ldl_cholesterol"] = (out["total_cholesterol"] * 0.62).round(1)
    out["hdl_cholesterol"] = np.clip(65 - 0.05 * (out["total_cholesterol"] - 200), 25, 95).round(1)
    out["triglycerides"] = np.clip(110 + 0.35 * (out["total_cholesterol"] - 180), 60, 420).round(1)
    fbs = pd.to_numeric(df["fbs"], errors="coerce").fillna(0)
    out["fasting_glucose"] = np.where(fbs == 1, 142.0, 96.0)
    out["hba1c"] = np.where(fbs == 1, 7.1, 5.4)
    out["bmi"] = np.clip(24.5 + 0.04 * (out["systolic_bp"] - 120) + 0.015 * (out["total_cholesterol"] - 200), 18.5, 45.0).round(1)
    out["creatinine"] = np.clip(0.85 + 0.15 * out["sex"] + 0.005 * (out["age"] - 45), 0.6, 2.5).round(2)
    cp = pd.to_numeric(df["cp"], errors="coerce").fillna(4)
    out["chest_pain_type"] = cp.map({1: 1, 2: 2, 3: 3, 4: 0}).fillna(0).astype(int)
    out["exercise_angina"] = pd.to_numeric(df["exang"], errors="coerce").fillna(0).astype(int)
    out["st_depression"] = pd.to_numeric(df["oldpeak"], errors="coerce").fillna(0.0)
    out["smoking_status"] = 0
    out["family_history_cvd"] = 0
    out["family_history_diabetes"] = 0
    out["pregnancies"] = 0
    out["insulin"] = np.nan
    target_raw = pd.to_numeric(df["num"], errors="coerce").fillna(0)
    out["cvd_target"] = (target_raw > 0).astype(int)
    out["diabetes_target"] = (fbs == 1).astype(int)
    return out


def load_or_fetch_pima_diabetes() -> tuple[pd.DataFrame, str]:
    """Load Pima Indians Diabetes dataset from raw cache or open URL."""
    dest = RAW_DIR / "pima_indians_diabetes.csv"
    downloaded = _download_file(PIMA_DIABETES_URL, dest)
    if downloaded and dest.exists():
        df = pd.read_csv(dest, names=PIMA_COLUMNS)
        source = "pima_indians_open_url"
    else:
        try:
            from sklearn.datasets import fetch_openml

            bunch = fetch_openml("diabetes", version=1, as_frame=True, parser="auto")
            df = bunch.frame.copy()
            df.columns = PIMA_COLUMNS
            df["outcome"] = (df["outcome"].astype(str) == "tested_positive").astype(int)
            dest.write_text(df.to_csv(index=False))
            source = "openml_diabetes"
        except Exception:
            logger.warning(
                "OpenML/Pima network unavailable; synthesizing Pima-schema benchmark sample."
            )
            df = _synthesize_pima_fallback(seed=202, n_rows=768)
            df.to_csv(dest, index=False)
            source = "synthetic_pima_schema_offline_fallback"
    return _harmonize_pima_diabetes(df), source


def _synthesize_pima_fallback(seed: int, n_rows: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    age = rng.gamma(shape=4.5, scale=7.4, size=n_rows).clip(21, 81).round(0)
    pregnancies = rng.poisson(lam=3.5, size=n_rows).clip(0, 17)
    bmi = rng.normal(32.0, 6.8, n_rows).clip(18, 55).round(1)
    glucose = (82 + 1.15 * bmi + 0.4 * age + rng.normal(0, 24, n_rows)).clip(55, 210).round(0)
    bp = (56 + 0.45 * bmi + 0.2 * age + rng.normal(0, 10, n_rows)).clip(40, 115).round(0)
    skin = (10 + 0.55 * bmi + rng.normal(0, 8, n_rows)).clip(7, 65).round(0)
    insulin = (0.9 * glucose + rng.normal(20, 45, n_rows)).clip(14, 450).round(0)
    pedigree = np.abs(rng.normal(0.47, 0.30, n_rows)).clip(0.08, 2.4).round(3)
    logit = (
        -5.8
        + 0.036 * glucose
        + 0.065 * bmi
        + 0.03 * age
        + 0.9 * pedigree
        + 0.08 * pregnancies
    )
    prob = 1 / (1 + np.exp(-logit))
    outcome = rng.binomial(1, prob)
    return pd.DataFrame(
        {
            "pregnancies": pregnancies,
            "glucose": glucose,
            "blood_pressure": bp,
            "skin_thickness": skin,
            "insulin": insulin,
            "bmi": bmi,
            "diabetes_pedigree": pedigree,
            "age": age,
            "outcome": outcome,
        }
    )


def _harmonize_pima_diabetes(df: pd.DataFrame) -> pd.DataFrame:
    """Map Pima Indians Diabetes columns into MediGraph's canonical schema.

    Note: In Pima, zeros in glucose, blood_pressure, skin_thickness, insulin,
    and bmi encode missingness — we convert them explicitly to NaN.
    """
    out = pd.DataFrame()
    out["patient_id"] = [f"PIMA-{i:04d}" for i in range(len(df))]
    out["visit_index"] = 1
    out["source"] = "pima_diabetes"
    out["age"] = pd.to_numeric(df["age"], errors="coerce")
    out["sex"] = 0  # Pima cohort consists of female patients
    glucose = pd.to_numeric(df["glucose"], errors="coerce").replace(0, np.nan)
    diastolic = pd.to_numeric(df["blood_pressure"], errors="coerce").replace(0, np.nan)
    bmi = pd.to_numeric(df["bmi"], errors="coerce").replace(0, np.nan)
    insulin = pd.to_numeric(df["insulin"], errors="coerce").replace(0, np.nan)
    pedigree = pd.to_numeric(df["diabetes_pedigree"], errors="coerce").fillna(0.4)

    out["fasting_glucose"] = glucose
    out["diastolic_bp"] = diastolic
    out["systolic_bp"] = (diastolic * 1.55 + 8.0).round(1)
    out["bmi"] = bmi
    out["insulin"] = insulin
    out["hba1c"] = ((glucose + 46.7) / 28.7).round(2)
    out["heart_rate"] = np.clip(70 + 0.25 * (bmi.fillna(30) - 25), 55, 115).round(1)
    out["total_cholesterol"] = np.clip(185 + 1.2 * (bmi.fillna(30) - 25), 130, 340).round(1)
    out["ldl_cholesterol"] = (out["total_cholesterol"] * 0.60).round(1)
    out["hdl_cholesterol"] = np.clip(55 - 0.6 * (bmi.fillna(30) - 25), 25, 85).round(1)
    out["triglycerides"] = np.clip(115 + 0.55 * (glucose.fillna(110) - 95), 60, 480).round(1)
    out["creatinine"] = np.clip(0.8 + 0.005 * (out["age"] - 30), 0.5, 2.2).round(2)
    out["chest_pain_type"] = 0
    out["exercise_angina"] = 0
    out["st_depression"] = 0.0
    out["smoking_status"] = 0
    out["family_history_cvd"] = 0
    out["family_history_diabetes"] = (pedigree >= 0.55).astype(int)
    out["pregnancies"] = pd.to_numeric(df["pregnancies"], errors="coerce").fillna(0).astype(int)
    out["diabetes_target"] = pd.to_numeric(df["outcome"], errors="coerce").fillna(0).astype(int)
    out["cvd_target"] = ((out["systolic_bp"].fillna(120) >= 145) & (out["age"] >= 50)).astype(int)
    return out


def generate_synthea_longitudinal_cohort(
    n_patients: int = 800,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a deterministic Synthea-style multi-visit longitudinal dataset.

    Each patient has 4 to 8 outpatient visits spaced roughly 90 days apart,
    exhibiting realistic latent trajectories (stable, improving, or progressive
    cardiometabolic deterioration) to support temporal feature engineering and
    early multi-indicator pattern detection.
    """
    rng = np.random.default_rng(seed)
    records: list[dict[str, Any]] = []

    base_date = pd.Timestamp("2024-01-15")
    for idx in range(n_patients):
        pid = f"SYN-{idx + 1:04d}"
        age0 = float(np.clip(rng.normal(52.0, 14.5), 21, 86))
        sex = int(rng.binomial(1, 0.50))
        smoking = int(rng.choice([0, 1, 2], p=[0.56, 0.26, 0.18]))
        fam_cvd = int(rng.binomial(1, 0.28))
        fam_dm = int(rng.binomial(1, 0.26))
        pregnancies = int(rng.poisson(1.8)) if sex == 0 else 0

        # Trajectory archetype: 50% stable, 20% improving, 30% progressive worsening
        archetype = rng.choice(["stable", "improving", "worsening"], p=[0.50, 0.20, 0.30])
        if archetype == "worsening":
            drift_bp = rng.uniform(2.5, 5.5)
            drift_glu = rng.uniform(4.0, 9.5)
            drift_bmi = rng.uniform(0.35, 0.85)
            drift_ldl = rng.uniform(3.0, 7.0)
            drift_hr = rng.uniform(1.0, 2.8)
        elif archetype == "improving":
            drift_bp = rng.uniform(-4.0, -1.5)
            drift_glu = rng.uniform(-6.0, -2.0)
            drift_bmi = rng.uniform(-0.6, -0.2)
            drift_ldl = rng.uniform(-5.5, -2.0)
            drift_hr = rng.uniform(-2.0, -0.5)
        else:
            drift_bp = rng.normal(0.0, 0.5)
            drift_glu = rng.normal(0.0, 0.8)
            drift_bmi = rng.normal(0.0, 0.1)
            drift_ldl = rng.normal(0.0, 0.8)
            drift_hr = rng.normal(0.0, 0.4)

        bmi0 = float(np.clip(rng.normal(27.5 + 1.5 * fam_dm, 5.2), 17.5, 48.0))
        sbp0 = float(np.clip(108 + 0.45 * age0 + 0.65 * (bmi0 - 25) + 6 * fam_cvd + rng.normal(0, 11), 92, 185))
        dbp0 = float(np.clip(sbp0 * rng.uniform(0.58, 0.68), 55, min(115, sbp0 - 15)))
        glu0 = float(np.clip(82 + 1.1 * (bmi0 - 22) + 0.25 * age0 + 9 * fam_dm + rng.normal(0, 14), 68, 220))
        ldl0 = float(np.clip(95 + 0.5 * age0 + 0.9 * (bmi0 - 24) + rng.normal(0, 22), 55, 220))
        hdl0 = float(np.clip(62 - 0.6 * (bmi0 - 24) - 6 * (smoking == 2) + rng.normal(0, 8), 26, 92))
        hr0 = float(np.clip(68 + 0.25 * (bmi0 - 25) + 4 * (smoking == 2) + rng.normal(0, 7), 48, 108))
        creat0 = float(np.clip(0.80 + 0.15 * sex + 0.006 * max(age0 - 40, 0) + rng.normal(0, 0.12), 0.55, 2.4))

        n_visits = int(rng.integers(4, 9))
        for v in range(n_visits):
            visit_date = base_date + pd.Timedelta(days=int(v * rng.integers(75, 110)))
            age = round(age0 + (v * 0.25), 1)
            bmi = float(np.clip(bmi0 + v * drift_bmi + rng.normal(0, 0.25), 16.5, 52.0))
            sbp = float(np.clip(sbp0 + v * drift_bp + rng.normal(0, 3.2), 85, 220))
            dbp = float(np.clip(dbp0 + v * (drift_bp * 0.55) + rng.normal(0, 2.2), 50, sbp - 14))
            glu = float(np.clip(glu0 + v * drift_glu + rng.normal(0, 4.5), 62, 340))
            hba1c = float(np.clip((glu + 46.7) / 28.7 + rng.normal(0, 0.15), 4.3, 13.0))
            ldl = float(np.clip(ldl0 + v * drift_ldl + rng.normal(0, 4.5), 45, 280))
            hdl = float(np.clip(hdl0 - v * (drift_bmi * 0.4) + rng.normal(0, 1.5), 22, 98))
            trig = float(np.clip(85 + 0.55 * (glu - 85) + 2.2 * (bmi - 24) + rng.normal(0, 18), 50, 520))
            total_chol = float(np.clip(ldl + hdl + trig * 0.2, 110, 390))
            hr = float(np.clip(hr0 + v * drift_hr + rng.normal(0, 2.5), 44, 135))
            creat = float(np.clip(creat0 + (0.02 * v if archetype == "worsening" else 0.0) + rng.normal(0, 0.04), 0.5, 3.5))

            cp_prob = float(np.clip(0.05 + 0.004 * max(sbp - 130, 0) + 0.08 * (archetype == "worsening"), 0.02, 0.55))
            ex_angina = int(rng.binomial(1, cp_prob))
            cp_type = int(rng.choice([0, 1, 2, 3], p=[0.65, 0.15, 0.12, 0.08])) if ex_angina else 0
            st_dep = float(np.clip((0.8 if ex_angina else 0.15) + 0.012 * max(sbp - 135, 0) + abs(rng.normal(0, 0.35)), 0, 5.0))

            # Explicit controlled missingness on secondary labs (~4%)
            trig_val = np.nan if rng.random() < 0.04 else round(trig, 1)
            insulin_val = np.nan if rng.random() < 0.10 else round(float(np.clip(0.75 * glu + 1.5 * (bmi - 22) + rng.normal(0, 15), 10, 380)), 1)

            cvd_logit = (
                -3.6
                + 0.045 * (age - 45)
                + 0.45 * sex
                + 0.032 * (sbp - 120)
                + 0.015 * (ldl - 110)
                - 0.025 * (hdl - 48)
                + 0.55 * (smoking == 2)
                + 0.65 * fam_cvd
                + 0.85 * ex_angina
                + 0.45 * st_dep
                + 0.25 * max(drift_bp, 0)
            )
            cvd_target = int(rng.binomial(1, 1 / (1 + np.exp(-cvd_logit))))

            dm_logit = (
                -4.2
                + 0.042 * (glu - 95)
                + 0.55 * (hba1c - 5.7)
                + 0.085 * (bmi - 25)
                + 0.022 * (age - 40)
                + 0.70 * fam_dm
                + 0.08 * pregnancies
                + 0.12 * max(drift_glu, 0)
            )
            dm_target = int(rng.binomial(1, 1 / (1 + np.exp(-dm_logit))))

            records.append(
                {
                    "patient_id": pid,
                    "visit_index": v + 1,
                    "visit_date": visit_date.strftime("%Y-%m-%d"),
                    "source": "synthea_style_synthetic",
                    "trajectory_archetype": archetype,
                    "age": age,
                    "sex": sex,
                    "bmi": round(bmi, 1),
                    "systolic_bp": round(sbp, 1),
                    "diastolic_bp": round(dbp, 1),
                    "heart_rate": round(hr, 1),
                    "fasting_glucose": round(glu, 1),
                    "hba1c": round(hba1c, 2),
                    "total_cholesterol": round(total_chol, 1),
                    "ldl_cholesterol": round(ldl, 1),
                    "hdl_cholesterol": round(hdl, 1),
                    "triglycerides": trig_val,
                    "creatinine": round(creat, 2),
                    "smoking_status": smoking,
                    "family_history_cvd": fam_cvd,
                    "family_history_diabetes": fam_dm,
                    "chest_pain_type": cp_type,
                    "exercise_angina": ex_angina,
                    "st_depression": round(st_dep, 2),
                    "pregnancies": pregnancies,
                    "insulin": insulin_val,
                    "cvd_target": cvd_target,
                    "diabetes_target": dm_target,
                }
            )

    return pd.DataFrame(records)


def compute_temporal_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Compute slope, rolling mean (window=3), and variability (std) per patient."""
    df = df.sort_values(["patient_id", "visit_index"]).reset_index(drop=True)
    # Initialize temporal columns
    for col in TRACKED_TEMPORAL_COLS:
        df[f"{col}_slope"] = 0.0
        df[f"{col}_rolling_mean"] = df[col]
        df[f"{col}_std"] = 0.0
    df["visit_count"] = 1

    grouped_frames: list[pd.DataFrame] = []
    for _, grp in df.groupby("patient_id", sort=False):
        grp = grp.copy()
        n = len(grp)
        grp["visit_count"] = np.arange(1, n + 1)
        for col in TRACKED_TEMPORAL_COLS:
            vals = grp[col].to_numpy(dtype=float)
            slopes = np.zeros(n, dtype=float)
            roll_means = np.zeros(n, dtype=float)
            stds = np.zeros(n, dtype=float)
            for i in range(n):
                window = vals[: i + 1]
                valid_idx = np.where(~np.isnan(window))[0]
                valid_vals = window[valid_idx]
                if len(valid_vals) == 0:
                    roll_means[i] = np.nan
                    slopes[i] = 0.0
                    stds[i] = 0.0
                else:
                    recent = valid_vals[-3:]
                    roll_means[i] = float(np.mean(recent))
                    stds[i] = float(np.std(valid_vals, ddof=1)) if len(valid_vals) >= 2 else 0.0
                    if len(valid_vals) >= 2:
                        x = valid_idx.astype(float)
                        x_centered = x - x.mean()
                        denom = float(np.sum(x_centered ** 2))
                        slopes[i] = float(np.sum(x_centered * (valid_vals - valid_vals.mean())) / denom) if denom > 0 else 0.0
                    else:
                        slopes[i] = 0.0
            grp[f"{col}_slope"] = np.round(slopes, 4)
            grp[f"{col}_rolling_mean"] = np.round(roll_means, 2)
            grp[f"{col}_std"] = np.round(stds, 3)
        grouped_frames.append(grp)

    return pd.concat(grouped_frames, ignore_index=True)


def main() -> None:
    """Prepare raw, synthetic, and processed datasets and write manifest."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    uci_df, uci_source = load_or_fetch_uci_heart()
    pima_df, pima_source = load_or_fetch_pima_diabetes()
    syn_df = generate_synthea_longitudinal_cohort(n_patients=800, seed=42)

    syn_path = SYNTHETIC_DIR / "synthea_longitudinal_visits.csv"
    syn_df.to_csv(syn_path, index=False)
    logger.info("Saved synthetic longitudinal dataset: %s (%d rows)", syn_path, len(syn_df))

    syn_with_temporal = compute_temporal_columns(syn_df)
    uci_with_temporal = compute_temporal_columns(uci_df)
    pima_with_temporal = compute_temporal_columns(pima_df)

    # Cardiovascular cohort: UCI Heart Disease + Synthetic cohort
    cvd_df = pd.concat([uci_with_temporal, syn_with_temporal], ignore_index=True)
    cvd_path = PROCESSED_DIR / "cardiovascular_cohort.csv"
    cvd_df.to_csv(cvd_path, index=False)

    # Diabetes cohort: Pima Indians Diabetes + Synthetic cohort
    dm_df = pd.concat([pima_with_temporal, syn_with_temporal], ignore_index=True)
    dm_path = PROCESSED_DIR / "diabetes_cohort.csv"
    dm_df.to_csv(dm_path, index=False)

    manifest = {
        "sources": {
            "uci_heart": uci_source,
            "pima_diabetes": pima_source,
            "synthetic_longitudinal": "deterministic_synthea_style_seed_42",
        },
        "row_counts": {
            "uci_heart": int(len(uci_df)),
            "pima_diabetes": int(len(pima_df)),
            "synthetic_visits": int(len(syn_df)),
            "synthetic_patients": int(syn_df["patient_id"].nunique()),
            "cardiovascular_cohort": int(len(cvd_df)),
            "diabetes_cohort": int(len(dm_df)),
        },
        "checksums_sha256": {
            "synthea_longitudinal_visits.csv": _sha256(syn_path),
            "cardiovascular_cohort.csv": _sha256(cvd_path),
            "diabetes_cohort.csv": _sha256(dm_path),
        },
    }
    manifest_path = PROCESSED_DIR / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    logger.info("Prepared all datasets successfully. Manifest written to %s", manifest_path)


if __name__ == "__main__":
    main()
