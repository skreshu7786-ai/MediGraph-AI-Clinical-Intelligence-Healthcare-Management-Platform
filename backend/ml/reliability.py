"""Data reliability scoring and fail-safe validation (Module 04).

Evaluates incoming patient/visit clinical measurements on a 0-100 scale based
on missingness, physiological contradictions, and clinical range bounds.
Low reliability (< threshold or critical physiological contradiction) blocks
silent prediction unless explicitly overridden.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

CORE_CLINICAL_FIELDS: dict[str, tuple[int, str]] = {
    "age": (15, "critical"),
    "sex": (10, "critical"),
    "systolic_bp": (12, "critical"),
    "diastolic_bp": (12, "critical"),
    "heart_rate": (10, "high"),
    "bmi": (8, "high"),
    "fasting_glucose": (12, "critical"),
    "hba1c": (8, "moderate"),
    "total_cholesterol": (6, "moderate"),
    "ldl_cholesterol": (6, "moderate"),
    "hdl_cholesterol": (5, "moderate"),
    "creatinine": (6, "moderate"),
}

PHYSIOLOGICAL_RANGES: dict[str, tuple[float, float, int]] = {
    "age": (18.0, 110.0, 30),
    "bmi": (10.0, 75.0, 25),
    "systolic_bp": (55.0, 280.0, 25),
    "diastolic_bp": (25.0, 180.0, 25),
    "heart_rate": (25.0, 230.0, 25),
    "fasting_glucose": (25.0, 700.0, 25),
    "hba1c": (3.0, 18.0, 20),
    "total_cholesterol": (60.0, 700.0, 15),
    "ldl_cholesterol": (15.0, 500.0, 15),
    "hdl_cholesterol": (10.0, 150.0, 15),
    "triglycerides": (20.0, 2000.0, 12),
    "creatinine": (0.2, 15.0, 15),
    "st_depression": (0.0, 10.0, 10),
    "insulin": (1.0, 900.0, 10),
}


@dataclass
class ReliabilityIssue:
    """Single data-quality deduction item."""

    field: str
    severity: str  # "critical" | "high" | "moderate"
    code: str
    message: str
    deduction: float


@dataclass
class ReliabilityReport:
    """Structured reliability evaluation result (0-100)."""

    score: float
    tier: str  # "high" | "moderate" | "low"
    is_safe_to_predict: bool
    critical_contradiction: bool
    missing_fields: list[str] = field(default_factory=list)
    issues: list[ReliabilityIssue] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize report into JSON-friendly dictionary."""
        return {
            "score": self.score,
            "tier": self.tier,
            "is_safe_to_predict": self.is_safe_to_predict,
            "critical_contradiction": self.critical_contradiction,
            "missing_fields": self.missing_fields,
            "issues": [asdict(item) for item in self.issues],
            "summary": self.summary,
        }


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, bool):
        return float(int(val))
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    # Treat NaN explicitly as missing
    if num != num:
        return None
    return num


def evaluate_data_reliability(
    record: Mapping[str, Any],
    fail_safe_threshold: float = 50.0,
) -> ReliabilityReport:
    """Compute a 0-100 reliability score for a patient/visit clinical payload.

    Args:
        record: Mapping of clinical measurements and demographic fields.
        fail_safe_threshold: Minimum score required for automatic prediction.

    Returns:
        ReliabilityReport with score, tier, fail-safe status, and itemized issues.
    """
    score = 100.0
    issues: list[ReliabilityIssue] = []
    missing_fields: list[str] = []
    critical_contradiction = False

    # 1. Check missingness on core clinical fields
    for field_name, (penalty, severity) in CORE_CLINICAL_FIELDS.items():
        val = _to_float(record.get(field_name))
        if val is None:
            missing_fields.append(field_name)
            score -= penalty
            issues.append(
                ReliabilityIssue(
                    field=field_name,
                    severity=severity,
                    code="missing_value",
                    message=f"Core clinical field '{field_name}' is missing or non-numeric.",
                    deduction=float(penalty),
                )
            )

    # 2. Check physiological bounds
    for field_name, (low, high, penalty) in PHYSIOLOGICAL_RANGES.items():
        val = _to_float(record.get(field_name))
        if val is None:
            continue
        if val < low or val > high:
            is_impossible = val < 0 and field_name != "st_depression"
            extra_penalty = 50.0 if is_impossible else float(penalty)
            if is_impossible:
                critical_contradiction = True
            score -= extra_penalty
            issues.append(
                ReliabilityIssue(
                    field=field_name,
                    severity="critical" if is_impossible else "high",
                    code="out_of_range",
                    message=(
                        f"'{field_name}' value {val} is outside plausible clinical range "
                        f"[{low}, {high}]."
                    ),
                    deduction=extra_penalty,
                )
            )

    # 3. Check physiological contradictions
    sbp = _to_float(record.get("systolic_bp"))
    dbp = _to_float(record.get("diastolic_bp"))
    if sbp is not None and dbp is not None and sbp <= dbp:
        critical_contradiction = True
        score -= 45.0
        issues.append(
            ReliabilityIssue(
                field="systolic_bp",
                severity="critical",
                code="contradictory_blood_pressure",
                message=(
                    f"Contradictory blood pressure: systolic_bp ({sbp}) <= "
                    f"diastolic_bp ({dbp})."
                ),
                deduction=45.0,
            )
        )

    sex = _to_float(record.get("sex"))
    pregnancies = _to_float(record.get("pregnancies"))
    if sex is not None and pregnancies is not None and int(sex) == 1 and pregnancies > 0:
        critical_contradiction = True
        score -= 30.0
        issues.append(
            ReliabilityIssue(
                field="pregnancies",
                severity="critical",
                code="contradictory_demographics",
                message="Contradictory record: male sex (1) paired with pregnancies > 0.",
                deduction=30.0,
            )
        )

    total_chol = _to_float(record.get("total_cholesterol"))
    ldl = _to_float(record.get("ldl_cholesterol"))
    hdl = _to_float(record.get("hdl_cholesterol"))
    if total_chol is not None and ldl is not None and hdl is not None:
        if (ldl + hdl) > (total_chol + 35.0):
            score -= 20.0
            issues.append(
                ReliabilityIssue(
                    field="total_cholesterol",
                    severity="high",
                    code="contradictory_lipid_panel",
                    message=(
                        f"Lipid panel inconsistency: LDL ({ldl}) + HDL ({hdl}) "
                        f"exceeds Total Cholesterol ({total_chol})."
                    ),
                    deduction=20.0,
                )
            )

    glu = _to_float(record.get("fasting_glucose"))
    hba1c = _to_float(record.get("hba1c"))
    if glu is not None and hba1c is not None:
        if (hba1c >= 10.0 and glu < 70.0) or (glu >= 280.0 and hba1c < 4.5):
            score -= 15.0
            issues.append(
                ReliabilityIssue(
                    field="hba1c",
                    severity="moderate",
                    code="glycemic_discordance",
                    message=(
                        f"Glycemic discordance between fasting_glucose ({glu}) and "
                        f"HbA1c ({hba1c}%)."
                    ),
                    deduction=15.0,
                )
            )

    final_score = round(max(0.0, min(100.0, score)), 1)
    if final_score >= 80.0 and not critical_contradiction:
        tier = "high"
    elif final_score >= fail_safe_threshold and not critical_contradiction:
        tier = "moderate"
    else:
        tier = "low"

    is_safe = final_score >= fail_safe_threshold and not critical_contradiction
    if not is_safe:
        summary = (
            f"Reliability score {final_score}/100 ({tier}). Fail-safe triggered: "
            "verify missing, out-of-range, or contradictory measurements before relying on risk estimates."
        )
    elif issues:
        summary = (
            f"Reliability score {final_score}/100 ({tier}) with {len(issues)} "
            "minor data-quality note(s)."
        )
    else:
        summary = f"Reliability score {final_score}/100 ({tier}). All core clinical checks passed."

    return ReliabilityReport(
        score=final_score,
        tier=tier,
        is_safe_to_predict=is_safe,
        critical_contradiction=critical_contradiction,
        missing_fields=missing_fields,
        issues=issues,
        summary=summary,
    )
