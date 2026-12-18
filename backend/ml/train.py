"""Model training, calibration, conformal wrapping, and evaluation pipeline.

Trains calibrated XGBoost risk predictors for:
1. Cardiovascular disease risk (`cardiovascular`)
2. Type 2 diabetes / metabolic risk (`diabetes`)

Saves serialized `.joblib` bundles to `backend/models/` and writes a complete
evaluation & fairness report (`evaluation_report.json`) reporting AUROC,
recall, precision, F1, calibration curve bins, confusion matrix, conformal
coverage, and Fairlearn subgroup audits.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from mapie.classification import SplitConformalClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.frozen import FrozenEstimator
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from ml.fairness import evaluate_subgroup_fairness
from ml.temporal import get_model_feature_names
from ml.uncertainty import FeatureOODDetector

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("medigraph.ml.train")

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = BACKEND_DIR / "models"


def _group_split(
    df: pd.DataFrame,
    test_size: float,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, hold_idx = next(splitter.split(df, groups=df["patient_id"]))
    return df.iloc[train_idx].reset_index(drop=True), df.iloc[hold_idx].reset_index(drop=True)


def train_single_disease_model(
    disease_name: str,
    csv_path: Path,
    target_col: str,
    seed: int = 42,
) -> dict[str, Any]:
    """Train, calibrate, conformalize, evaluate, and persist one disease model."""
    logger.info("Loading cohort for '%s' from %s", disease_name, csv_path)
    df = pd.read_csv(csv_path)
    feature_cols = get_model_feature_names()

    # Patient-grouped 60% train / 20% calibration+conformal / 20% test split
    train_cal_df, test_df = _group_split(df, test_size=0.20, seed=seed)
    train_df, cal_df = _group_split(train_cal_df, test_size=0.25, seed=seed + 1)

    X_train, y_train = train_df[feature_cols], train_df[target_col].astype(int).to_numpy()
    X_cal, y_cal = cal_df[feature_cols], cal_df[target_col].astype(int).to_numpy()
    X_test, y_test = test_df[feature_cols], test_df[target_col].astype(int).to_numpy()

    pos_count = max(int(np.sum(y_train == 1)), 1)
    neg_count = max(int(np.sum(y_train == 0)), 1)
    scale_pos_weight = min(max(neg_count / pos_count, 0.5), 4.0)

    base_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median").set_output(transform="pandas")),
            (
                "clf",
                XGBClassifier(
                    n_estimators=180,
                    max_depth=4,
                    learning_rate=0.05,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    reg_lambda=1.5,
                    scale_pos_weight=scale_pos_weight,
                    eval_metric="logloss",
                    random_state=seed,
                    n_jobs=2,
                ),
            ),
        ]
    )
    base_pipeline.fit(X_train, y_train)

    # Split calibration & conformalize cleanly without patient overlap
    cal_split_a, cal_split_b = _group_split(cal_df, test_size=0.50, seed=seed + 2)
    X_calib, y_calib = cal_split_a[feature_cols], cal_split_a[target_col].astype(int).to_numpy()
    X_conf, y_conf = cal_split_b[feature_cols], cal_split_b[target_col].astype(int).to_numpy()

    calibrated_model = CalibratedClassifierCV(
        estimator=FrozenEstimator(base_pipeline),
        method="sigmoid",
    )
    calibrated_model.fit(X_calib, y_calib)

    conformal_model = SplitConformalClassifier(
        estimator=calibrated_model,
        confidence_level=0.90,
        conformity_score="lac",
        prefit=True,
        random_state=seed,
    )
    conformal_model.conformalize(X_conf, y_conf)

    ood_detector = FeatureOODDetector(z_threshold=3.5).fit(X_train)

    # Evaluate on held-out patient test set at clinical screening threshold (0.30 = Medium+ risk)
    screening_threshold = 0.30
    y_prob = calibrated_model.predict_proba(X_test)[:, 1]
    y_pred = (y_prob >= screening_threshold).astype(int)

    auroc = float(roc_auc_score(y_test, y_prob))
    auprc = float(average_precision_score(y_test, y_prob))
    recall = float(recall_score(y_test, y_pred, zero_division=0))
    precision = float(precision_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    brier = float(brier_score_loss(y_test, y_prob))
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1]).tolist()
    tn, fp = cm[0][0], cm[0][1]
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0

    prob_true, prob_pred = calibration_curve(y_test, y_prob, n_bins=8, strategy="uniform")
    calibration_bins = [
        {"mean_predicted": round(float(pp), 4), "fraction_positive": round(float(pt), 4)}
        for pp, pt in zip(prob_pred, prob_true)
    ]

    # Empirical conformal coverage on test set
    _, test_sets = conformal_model.predict_set(X_test)
    test_sets_arr = np.asarray(test_sets)
    if test_sets_arr.ndim == 3:
        test_sets_arr = test_sets_arr[:, :, 0]
    covered = [bool(test_sets_arr[i, y_test[i]]) for i in range(len(y_test))]
    empirical_coverage = float(np.mean(covered))

    fairness_report = evaluate_subgroup_fairness(
        y_true=y_test,
        y_prob=y_prob,
        sex_series=test_df["sex"],
        age_series=test_df["age"],
        threshold=screening_threshold,
    )
    overall_ece = fairness_report["by_sex"]["overall_calibration_ece"]

    model_bundle = {
        "disease": disease_name,
        "model_version": f"{disease_name}-xgb-v1.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "feature_names": feature_cols,
        "base_pipeline": base_pipeline,
        "calibrated_model": calibrated_model,
        "conformal_model": conformal_model,
        "ood_detector": ood_detector,
        "calibration_ece": overall_ece,
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    bundle_path = MODELS_DIR / f"{disease_name}_risk_bundle.joblib"
    joblib.dump(model_bundle, bundle_path)
    logger.info(
        "[%s] Saved bundle -> %s | AUROC=%.4f Recall=%.4f Precision=%.4f F1=%.4f Coverage=%.4f",
        disease_name,
        bundle_path,
        auroc,
        recall,
        precision,
        f1,
        empirical_coverage,
    )

    return {
        "disease": disease_name,
        "model_version": model_bundle["model_version"],
        "trained_at": model_bundle["trained_at"],
        "splits": {
            "train_rows": int(len(train_df)),
            "calibration_rows": int(len(cal_df)),
            "test_rows": int(len(test_df)),
            "test_positive_rate": round(float(np.mean(y_test)), 4),
        },
        "metrics": {
            "auroc": round(auroc, 4),
            "auprc": round(auprc, 4),
            "recall": round(recall, 4),
            "sensitivity": round(recall, 4),
            "specificity": round(specificity, 4),
            "precision": round(precision, 4),
            "f1": round(f1, 4),
            "brier_score": round(brier, 4),
            "calibration_ece": overall_ece,
            "conformal_target_coverage": 0.90,
            "conformal_empirical_coverage": round(empirical_coverage, 4),
            "confusion_matrix": {
                "labels": ["Low/Negative (0)", "Elevated/Positive (1)"],
                "matrix": cm,
            },
            "calibration_curve": calibration_bins,
        },
        "fairness": fairness_report,
    }


def train_all() -> dict[str, Any]:
    """Train both cardiovascular and diabetes models and persist evaluation report."""
    cvd_report = train_single_disease_model(
        disease_name="cardiovascular",
        csv_path=PROCESSED_DIR / "cardiovascular_cohort.csv",
        target_col="cvd_target",
        seed=42,
    )
    dm_report = train_single_disease_model(
        disease_name="diabetes",
        csv_path=PROCESSED_DIR / "diabetes_cohort.csv",
        target_col="diabetes_target",
        seed=42,
    )

    full_report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Decision support only. Not a diagnosis. A clinician makes the final decision.",
        "models": {
            "cardiovascular": cvd_report,
            "diabetes": dm_report,
        },
    }
    report_path = MODELS_DIR / "evaluation_report.json"
    report_path.write_text(json.dumps(full_report, indent=2))
    logger.info("Evaluation & fairness report written to %s", report_path)
    return full_report


if __name__ == "__main__":
    train_all()
