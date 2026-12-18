"""Prediction service orchestrating reliability, ML, SHAP, MAPIE, counterfactuals, and graph."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib

from app.core.config import get_settings
from app.core.neo4j_client import get_graph_service
from ml.counterfactual import compute_counterfactual_sweep
from ml.explain import explain_single_prediction
from ml.patterns import detect_early_risk_patterns
from ml.reliability import evaluate_data_reliability
from ml.temporal import build_feature_dataframe
from ml.uncertainty import compute_uncertainty_summary


@lru_cache(maxsize=8)
def _load_bundle_cached(resolved_path: str, mtime_ns: int) -> dict[str, Any]:
    return joblib.load(resolved_path)


def load_model_bundles(
    artifact_overrides: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Load persisted cardiovascular and diabetes `.joblib` model bundles."""
    settings = get_settings()
    model_dir = Path(settings.MODEL_DIR)
    bundles: dict[str, dict[str, Any]] = {}
    for disease in ("cardiovascular", "diabetes"):
        override = (artifact_overrides or {}).get(disease)
        path = Path(override) if override else (model_dir / f"{disease}_risk_bundle.joblib")
        if not path.is_absolute():
            # Support relative paths stored in ModelVersion.artifact_path (`backend/models/...` or `models/...`)
            candidate = model_dir / path.name if not (model_dir.parent / path).exists() else (model_dir.parent / path)
            path = candidate if candidate.exists() else path
        if not path.exists():
            raise FileNotFoundError(
                f"Model bundle missing at {path}. Run `python -m ml.train` first."
            )
        bundles[disease] = _load_bundle_cached(str(path.resolve()), path.stat().st_mtime_ns)
    return bundles


load_model_bundles.cache_clear = _load_bundle_cached.cache_clear  # type: ignore[attr-defined]


def _higher_tier(tier_a: str, tier_b: str) -> str:
    rank = {"Low": 0, "Medium": 1, "High": 2}
    return tier_a if rank.get(tier_a, 0) >= rank.get(tier_b, 0) else tier_b


def _extract_graph_seed_keys(
    current_visit: dict[str, Any],
    cvd_shap: dict[str, Any],
    dm_shap: dict[str, Any],
    early_warning_triggered: bool,
) -> list[str]:
    keys: list[str] = []
    for item in cvd_shap.get("top_contributions", [])[:3]:
        keys.append(str(item["feature"]))
    for item in dm_shap.get("top_contributions", [])[:3]:
        if str(item["feature"]) not in keys:
            keys.append(str(item["feature"]))
    if (current_visit.get("systolic_bp") or 0) >= 130 and "systolic_bp" not in keys:
        keys.append("systolic_bp")
    if (current_visit.get("fasting_glucose") or 0) >= 100 and "fasting_glucose" not in keys:
        keys.append("fasting_glucose")
    if (current_visit.get("hba1c") or 0) >= 5.7 and "hba1c" not in keys:
        keys.append("hba1c")
    if early_warning_triggered:
        keys.append("early_warning")
    return keys[:6]


def _generate_decision_support_insights(
    reliability: dict[str, Any],
    cvd_pred: dict[str, Any],
    dm_pred: dict[str, Any],
    cvd_shap: dict[str, Any],
    dm_shap: dict[str, Any],
    patterns: dict[str, Any],
    graph_data: dict[str, Any] | None,
) -> list[str]:
    insights: list[str] = []

    if not reliability["is_safe_to_predict"]:
        insights.append(
            f"Data reliability is low ({reliability['score']}/100). Prediction was generated only "
            "because explicit override was requested; repeat or verify flagged measurements."
        )

    cvd_prob = cvd_pred["calibrated_probability"]
    dm_prob = dm_pred["calibrated_probability"]
    insights.append(
        f"Cardiovascular model probability: {cvd_prob:.1%} ({cvd_pred['risk_tier']} tier, "
        f"90% conformal interval [{cvd_pred['probability_interval']['lower']:.1%}, "
        f"{cvd_pred['probability_interval']['upper']:.1%}])."
    )
    insights.append(
        f"Metabolic/Diabetes model probability: {dm_prob:.1%} ({dm_pred['risk_tier']} tier, "
        f"90% conformal interval [{dm_pred['probability_interval']['lower']:.1%}, "
        f"{dm_pred['probability_interval']['upper']:.1%}])."
    )

    if cvd_pred["ood"]["is_ood"] or dm_pred["ood"]["is_ood"]:
        insights.append(
            "Out-of-distribution alert: one or more inputs lie far outside training ranges; "
            "interpret model confidence conservatively."
        )

    top_cvd = [c["label"] for c in cvd_shap.get("top_contributions", [])[:3] if c["shap_value"] > 0]
    top_dm = [c["label"] for c in dm_shap.get("top_contributions", [])[:3] if c["shap_value"] > 0]
    if top_cvd:
        insights.append(f"Top positive cardiovascular drivers (SHAP): {', '.join(top_cvd)}.")
    if top_dm:
        insights.append(f"Top positive diabetes drivers (SHAP): {', '.join(top_dm)}.")

    if patterns.get("early_warning_triggered"):
        insights.append(patterns["summary"])

    if graph_data and graph_data.get("nodes"):
        monitoring = [
            n["name"]
            for n in graph_data["nodes"]
            if n.get("label") == "MonitoringConcept"
        ][:3]
        if monitoring:
            insights.append(
                f"Evidence-linked monitoring concepts in knowledge graph: {', '.join(monitoring)}."
            )

    insights.append(
        "Decision support only. Not a diagnosis. A clinician makes the final decision."
    )
    return insights


def run_clinical_prediction(
    current_visit: dict[str, Any],
    prior_visits: list[dict[str, Any]],
    force_predict: bool = False,
    include_counterfactuals: bool = True,
    include_graph: bool = True,
    graph_hops: int = 2,
    active_model_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute full reliability-gated risk, uncertainty, SHAP, counterfactual, and graph pipeline."""
    settings = get_settings()
    reliability_report = evaluate_data_reliability(
        current_visit,
        fail_safe_threshold=settings.RELIABILITY_FAIL_SAFE_THRESHOLD,
    )
    reliability_dict = reliability_report.to_dict()
    timeline = prior_visits + [current_visit]
    pattern_report = detect_early_risk_patterns(timeline).to_dict()

    warnings: list[str] = []
    if not reliability_report.is_safe_to_predict:
        warnings.append(reliability_report.summary)
        if not force_predict:
            return {
                "status": "low_reliability_warning",
                "overall_risk_tier": None,
                "reliability": reliability_dict,
                "warnings": warnings,
                "temporal_summary": None,
                "early_risk_patterns": pattern_report,
                "predictions": None,
                "explanations": None,
                "counterfactuals": None,
                "knowledge_graph": None,
                "decision_support_insights": [
                    reliability_report.summary,
                    "Verify missing, out-of-range, or contradictory inputs before running prediction.",
                    "Decision support only. Not a diagnosis. A clinician makes the final decision.",
                ],
            }
        warnings.append(
            "Explicit override enabled (force_predict=true) despite low reliability score."
        )

    artifact_paths = {
        d: meta["artifact_path"]
        for d, meta in (active_model_overrides or {}).items()
        if meta.get("artifact_path")
    }
    bundles = load_model_bundles(artifact_overrides=artifact_paths or None)
    feature_df, temporal_summary = build_feature_dataframe(current_visit, prior_visits)

    cvd_bundle = bundles["cardiovascular"]
    dm_bundle = bundles["diabetes"]

    cvd_version = (active_model_overrides or {}).get("cardiovascular", {}).get(
        "version"
    ) or cvd_bundle.get("model_version", "cardiovascular-xgb-v1.0")
    dm_version = (active_model_overrides or {}).get("diabetes", {}).get(
        "version"
    ) or dm_bundle.get("model_version", "diabetes-xgb-v1.0")

    cvd_pred = compute_uncertainty_summary(
        cvd_bundle["calibrated_model"],
        cvd_bundle["conformal_model"],
        feature_df,
        cvd_bundle["ood_detector"],
        calibration_ece=float(cvd_bundle.get("calibration_ece", 0.04)),
    )
    dm_pred = compute_uncertainty_summary(
        dm_bundle["calibrated_model"],
        dm_bundle["conformal_model"],
        feature_df,
        dm_bundle["ood_detector"],
        calibration_ece=float(dm_bundle.get("calibration_ece", 0.04)),
    )

    if cvd_pred["ood"]["is_ood"]:
        warnings.append(f"Cardiovascular model OOD alert: {cvd_pred['ood']['reason']}")
    if dm_pred["ood"]["is_ood"]:
        warnings.append(f"Diabetes model OOD alert: {dm_pred['ood']['reason']}")
    if pattern_report["early_warning_triggered"]:
        warnings.append(pattern_report["summary"])

    overall_tier = _higher_tier(cvd_pred["risk_tier"], dm_pred["risk_tier"])

    cvd_shap = explain_single_prediction(cvd_bundle["base_pipeline"], feature_df, top_k=8)
    dm_shap = explain_single_prediction(dm_bundle["base_pipeline"], feature_df, top_k=8)

    counterfactuals = None
    if include_counterfactuals:
        counterfactuals = {
            "cardiovascular": compute_counterfactual_sweep(
                cvd_bundle["calibrated_model"],
                current_visit,
                prior_visits,
                features_to_sweep=["systolic_bp", "ldl_cholesterol", "bmi", "fasting_glucose"],
            ),
            "diabetes": compute_counterfactual_sweep(
                dm_bundle["calibrated_model"],
                current_visit,
                prior_visits,
                features_to_sweep=["fasting_glucose", "hba1c", "bmi", "systolic_bp"],
            ),
        }

    graph_data = None
    if include_graph:
        seed_keys = _extract_graph_seed_keys(
            current_visit,
            cvd_shap,
            dm_shap,
            bool(pattern_report["early_warning_triggered"]),
        )
        graph_data = get_graph_service().traverse(seed_keys, hops=graph_hops)

    insights = _generate_decision_support_insights(
        reliability=reliability_dict,
        cvd_pred=cvd_pred,
        dm_pred=dm_pred,
        cvd_shap=cvd_shap,
        dm_shap=dm_shap,
        patterns=pattern_report,
        graph_data=graph_data,
    )

    # Clean NaNs in temporal summary for JSON serialization
    clean_temporal = {
        k: (None if isinstance(v, float) and v != v else v)
        for k, v in temporal_summary.items()
    }

    return {
        "status": "completed",
        "overall_risk_tier": overall_tier,
        "model_versions": {
            "cardiovascular": cvd_version,
            "diabetes": dm_version,
        },
        "reliability": reliability_dict,
        "warnings": warnings,
        "temporal_summary": clean_temporal,
        "early_risk_patterns": pattern_report,
        "predictions": {
            "cardiovascular": cvd_pred,
            "diabetes": dm_pred,
        },
        "explanations": {
            "cardiovascular": cvd_shap,
            "diabetes": dm_shap,
        },
        "counterfactuals": counterfactuals,
        "knowledge_graph": graph_data,
        "decision_support_insights": insights,
    }
