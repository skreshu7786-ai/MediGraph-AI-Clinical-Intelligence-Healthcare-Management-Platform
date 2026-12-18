"""Cohort data drift detection comparing live clinical inputs vs training baselines."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

MONITORED_DRIFT_FEATURES: list[str] = [
    "age",
    "bmi",
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "fasting_glucose",
    "hba1c",
    "ldl_cholesterol",
]


def compute_feature_drift(
    live_snapshots: Sequence[Mapping[str, Any]],
    ood_detector: Any,
    min_samples: int = 5,
) -> dict[str, Any]:
    """Compare recent prediction input snapshots against persisted training distribution baselines."""
    n = len(live_snapshots)
    if n < min_samples:
        return {
            "sample_size": n,
            "min_required": min_samples,
            "overall_status": "insufficient_data",
            "features": [],
            "note": f"Collect at least {min_samples} non-what-if clinical assessments before assessing cohort drift.",
        }

    feature_reports: list[dict[str, Any]] = []
    max_shift_z = 0.0
    drifted_count = 0

    for feat in MONITORED_DRIFT_FEATURES:
        train_mean = float(ood_detector.means.get(feat, 0.0))
        train_std = max(float(ood_detector.stds.get(feat, 1.0)), 1e-6)
        q01 = float(ood_detector.q01.get(feat, train_mean))
        q99 = float(ood_detector.q99.get(feat, train_mean))

        vals: list[float] = []
        for snap in live_snapshots:
            raw = snap.get(feat)
            if raw is None or isinstance(raw, bool):
                continue
            try:
                f = float(raw)
                if f == f:
                    vals.append(f)
            except (TypeError, ValueError):
                continue

        if not vals:
            continue

        arr = np.asarray(vals, dtype=float)
        live_mean = float(np.mean(arr))
        live_std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        mean_shift_z = abs(live_mean - train_mean) / train_std
        tail_exceed_rate = float(np.mean((arr < q01) | (arr > q99)))

        if mean_shift_z > max_shift_z:
            max_shift_z = mean_shift_z

        status = "stable"
        if mean_shift_z >= 1.5 or tail_exceed_rate >= 0.20:
            status = "significant_drift"
            drifted_count += 1
        elif mean_shift_z >= 0.8 or tail_exceed_rate >= 0.10:
            status = "moderate_drift"
            drifted_count += 1

        feature_reports.append(
            {
                "feature": feat,
                "observed_n": len(vals),
                "train_mean": round(train_mean, 2),
                "train_std": round(train_std, 2),
                "live_mean": round(live_mean, 2),
                "live_std": round(live_std, 2),
                "standardized_shift_z": round(mean_shift_z, 3),
                "tail_exceedance_rate": round(tail_exceed_rate, 3),
                "status": status,
            }
        )

    if any(f["status"] == "significant_drift" for f in feature_reports):
        overall = "significant_drift"
    elif drifted_count > 0:
        overall = "moderate_drift"
    else:
        overall = "stable"

    return {
        "sample_size": n,
        "min_required": min_samples,
        "overall_status": overall,
        "max_standardized_shift_z": round(max_shift_z, 3),
        "drifted_feature_count": drifted_count,
        "features": feature_reports,
        "note": "Compares recent non-what-if patient assessments against training cohort baselines.",
    }
