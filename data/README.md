# MediGraph AI – Data Sources, Licenses & Privacy Policy

> **Zero Real-Patient Data Policy:** MediGraph AI **never** uses, stores, or generates Protected Health Information (PHI) from real individuals. All datasets in `data/` are strictly open public research benchmarks or deterministically generated synthetic longitudinal records.

## 1. Open Reference Datasets (`data/raw/`)

### 1.1 UCI Heart Disease Dataset (Cleveland)
- **Source:** UCI Machine Learning Repository — Heart Disease Data Set (`processed.cleveland.data`), Janosi, Steinbrunn, Pfisterer & Detrano (1988).
- **URL:** `https://archive.ics.uci.edu/dataset/45/heart+disease`
- **License:** Creative Commons Attribution 4.0 International (CC BY 4.0).
- **Usage in MediGraph AI:** Harmonized baseline cardiovascular risk features (`age`, `sex`, `chest_pain_type`, `resting_bp` -> `systolic_bp`, `chol` -> `total_cholesterol`, `fbs`, `thalach` -> `max_heart_rate`, `exang` -> `exercise_angina`, `oldpeak` -> `st_depression`, target `cvd_risk`).

### 1.2 Pima Indians Diabetes Dataset
- **Source:** National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK), distributed via OpenML (`diabetes`, version 1) / Kaggle / UCI archive.
- **License:** Open public domain / CC0 research benchmark.
- **Usage in MediGraph AI:** Harmonized baseline metabolic/diabetes risk features (`pregnancies`, `glucose` -> `fasting_glucose`, `blood_pressure` -> `diastolic_bp`, `insulin`, `bmi`, `diabetes_pedigree` -> `family_history_diabetes` proxy, `age`, target `diabetes_risk`).

## 2. Synthea-Style Multi-Visit Synthetic Cohort (`data/synthetic/`)
- **Generator:** `data/prepare_data.py` (`seed=42`)
- **Purpose:** Cross-sectional datasets (UCI Heart Disease and Pima Diabetes) contain only one snapshot per subject. To train and evaluate **Module 01 (Temporal Health Intelligence: slope, rolling mean, variability)** and **Module 07 (Early Risk Pattern Detection: 3+ worsening indicators)** faithfully, we generate a synthetic longitudinal outpatient cohort of 800 patients with 4–8 sequential visits each (~4,800 visits total).
- **Characteristics:**
  - Physiological correlations grounded in published clinical epidemiology (e.g., age/BMI/BP/glucose/lipid covariance, pulse pressure constraints `systolic_bp > diastolic_bp`, HbA1c–fasting glucose alignment).
  - Controlled missingness (`~3–5%` in optional labs) so explicit missing-value handling is exercised.
  - Synthetic patient IDs (`SYN-0001` .. `SYN-0800`) and non-identifying fictional metadata.

## 3. Processed Datasets (`data/processed/`)
- `cardiovascular_cohort.csv`: Harmonized UCI Heart Disease + longitudinal synthetic visits with temporal summary columns (`*_slope`, `*_rolling_mean`, `*_std`).
- `diabetes_cohort.csv`: Harmonized Pima Diabetes + longitudinal synthetic visits with temporal summary columns.
- `dataset_manifest.json`: Row counts, provenance, feature list, and SHA-256 checksums produced by `data/prepare_data.py`.
