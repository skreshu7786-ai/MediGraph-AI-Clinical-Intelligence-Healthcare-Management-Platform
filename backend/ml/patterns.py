"""Early risk pattern detection across consecutive visits (Module 07).

Flags when 3 or more clinical indicators worsen consistently across consecutive
visits, enabling proactive clinical review before acute thresholds are crossed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

# (direction, minimum meaningful delta per step to ignore measurement jitter)
# direction: +1 means higher values are worse; -1 means lower values are worse.
INDICATOR_WORSENING_RULES: dict[str, tuple[int, float, str]] = {
    "systolic_bp": (+1, 1.5, "mmHg"),
    "diastolic_bp": (+1, 1.0, "mmHg"),
    "heart_rate": (+1, 1.5, "bpm"),
    "bmi": (+1, 0.15, "kg/m²"),
    "fasting_glucose": (+1, 2.0, "mg/dL"),
    "hba1c": (+1, 0.10, "%"),
    "ldl_cholesterol": (+1, 2.0, "mg/dL"),
    "hdl_cholesterol": (-1, 1.0, "mg/dL"),
    "triglycerides": (+1, 3.0, "mg/dL"),
    "creatinine": (+1, 0.03, "mg/dL"),
}

DISCLAIMER_TEXT = "Decision support only. Not a diagnosis. A clinician makes the final decision."


@dataclass
class WorseningIndicator:
    """Details for a single indicator worsening across consecutive visits."""

    indicator: str
    direction: str  # "increasing" | "decreasing"
    consecutive_visits: int
    values: list[float]
    total_change: float
    unit: str


@dataclass
class EarlyRiskPatternReport:
    """Early multi-indicator deterioration alert summary."""

    early_warning_triggered: bool
    worsening_count: int
    min_indicators_threshold: int
    min_consecutive_visits: int
    worsening_indicators: list[WorseningIndicator] = field(default_factory=list)
    summary: str = ""
    disclaimer: str = DISCLAIMER_TEXT

    def to_dict(self) -> dict[str, Any]:
        """Serialize alert report into JSON-friendly dictionary."""
        return {
            "early_warning_triggered": self.early_warning_triggered,
            "worsening_count": self.worsening_count,
            "min_indicators_threshold": self.min_indicators_threshold,
            "min_consecutive_visits": self.min_consecutive_visits,
            "worsening_indicators": [asdict(w) for w in self.worsening_indicators],
            "summary": self.summary,
            "disclaimer": self.disclaimer,
        }


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return None if num != num else num


def detect_early_risk_patterns(
    visits: Sequence[Mapping[str, Any]],
    min_consecutive_visits: int = 3,
    min_worsening_indicators: int = 3,
) -> EarlyRiskPatternReport:
    """Detect whether >= 3 clinical indicators worsen over consecutive visits.

    Args:
        visits: Chronologically ordered visit snapshots (oldest -> newest).
        min_consecutive_visits: Minimum number of consecutive visits showing a
            monotonically worsening trend (default 3 visits = 2 consecutive worsening steps).
        min_worsening_indicators: Minimum count of simultaneously worsening
            indicators required to trigger an early risk pattern flag (default 3).

    Returns:
        EarlyRiskPatternReport detailing any triggered multi-indicator patterns.
    """
    if len(visits) < min_consecutive_visits:
        return EarlyRiskPatternReport(
            early_warning_triggered=False,
            worsening_count=0,
            min_indicators_threshold=min_worsening_indicators,
            min_consecutive_visits=min_consecutive_visits,
            summary=(
                f"Insufficient visit history ({len(visits)} visit(s)); at least "
                f"{min_consecutive_visits} consecutive visits are required for trend detection."
            ),
        )

    recent_visits = list(visits[-min_consecutive_visits:])
    flagged: list[WorseningIndicator] = []

    for indicator, (sign, min_step, unit) in INDICATOR_WORSENING_RULES.items():
        vals = [_to_float(v.get(indicator)) for v in recent_visits]
        if any(v is None for v in vals):
            continue
        numeric_vals = [float(v) for v in vals if v is not None]
        deltas = [
            (numeric_vals[i + 1] - numeric_vals[i]) * sign
            for i in range(len(numeric_vals) - 1)
        ]
        if all(delta >= min_step for delta in deltas):
            flagged.append(
                WorseningIndicator(
                    indicator=indicator,
                    direction="increasing" if sign > 0 else "decreasing",
                    consecutive_visits=min_consecutive_visits,
                    values=[round(v, 2) for v in numeric_vals],
                    total_change=round(numeric_vals[-1] - numeric_vals[0], 2),
                    unit=unit,
                )
            )

    triggered = len(flagged) >= min_worsening_indicators
    if triggered:
        names = ", ".join(w.indicator for w in flagged)
        summary = (
            f"Early risk pattern detected: {len(flagged)} indicators ({names}) "
            f"worsened consecutively over the last {min_consecutive_visits} visits."
        )
    elif flagged:
        names = ", ".join(w.indicator for w in flagged)
        summary = (
            f"{len(flagged)} indicator(s) worsened ({names}), below the "
            f"{min_worsening_indicators}-indicator early-warning threshold."
        )
    else:
        summary = (
            f"No multi-indicator consecutive worsening detected across the last "
            f"{min_consecutive_visits} visits."
        )

    return EarlyRiskPatternReport(
        early_warning_triggered=triggered,
        worsening_count=len(flagged),
        min_indicators_threshold=min_worsening_indicators,
        min_consecutive_visits=min_consecutive_visits,
        worsening_indicators=flagged,
        summary=summary,
    )
