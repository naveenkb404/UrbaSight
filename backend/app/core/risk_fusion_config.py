"""Documented, configurable Risk Fusion Engine parameters and scoring methodology.

These starting weights and thresholds are transparent, deterministic defaults
designed to prioritize human audit review — not scientifically validated
fraud probabilities or judicial determinations.
"""

from dataclasses import dataclass
from typing import Dict, Tuple

SCORING_CONFIG_VERSION = "rf-v1.0"

RISK_FUSION_DISCLAIMER = (
    "UrbaSight Risk Fusion assessments synthesize deterministic analytical signals from "
    "six monitoring engines to prioritize human audit review. Scores and classifications "
    "do not represent confirmed fraud, corruption, collusion, or legal liability."
)


@dataclass(frozen=True)
class DimensionConfig:
    key: str
    label: str
    weight_pct: float
    source_engines: Tuple[str, ...]
    rationale: str


RISK_DIMENSIONS: Tuple[DimensionConfig, ...] = (
    DimensionConfig(
        key="PROJECT_EXECUTION",
        label="Project Execution Risk",
        weight_pct=20.0,
        source_engines=("PROJECT_PULSE",),
        rationale="Tracks schedule slippage, overdue deadlines, and stalled physical progress.",
    ),
    DimensionConfig(
        key="FINANCIAL",
        label="Financial & Expenditure Risk",
        weight_pct=25.0,
        source_engines=("FAIR_COST",),
        rationale="Weighted highest because budget overruns and spend-vs-progress variance directly impact public funds.",
    ),
    DimensionConfig(
        key="GEOGRAPHICAL",
        label="Geographical & Terrain Risk",
        weight_pct=10.0,
        source_engines=("GEO_TEMPORAL", "TERRA_VERIFY"),
        rationale="Captures PostGIS proximity overlap, implausible coordinates, and terrain review indicators.",
    ),
    DimensionConfig(
        key="EVIDENCE_VERIFICATION",
        label="Evidence Verification Risk",
        weight_pct=15.0,
        source_engines=("VISION_VERIFY",),
        rationale="Evaluates quality, consistency, and human verification coverage of submitted field evidence.",
    ),
    DimensionConfig(
        key="NETWORK_RELATIONSHIPS",
        label="Network & Entity Relationship Risk",
        weight_pct=15.0,
        source_engines=("NETWORK_GUARD",),
        rationale="Highlights unusual contractor/authority concentrations and multi-project risk clusters.",
    ),
    DimensionConfig(
        key="DATA_RELIABILITY",
        label="Data Reliability & Completeness",
        weight_pct=15.0,
        source_engines=(
            "PROJECT_PULSE",
            "FAIR_COST",
            "GEO_TEMPORAL",
            "VISION_VERIFY",
            "NETWORK_GUARD",
            "TERRA_VERIFY",
        ),
        rationale="Measures transparency gaps (missing timelines, coordinates, entities, or evidence) distinctly from anomaly severity.",
    ),
)

DIMENSION_WEIGHT_MAP: Dict[str, float] = {d.key: d.weight_pct for d in RISK_DIMENSIONS}

# Deterministic severity points for non-duplicate analytical signals (0..100 scale)
SEVERITY_BASE_SCORE: Dict[str, float] = {
    "INSUFFICIENT_DATA": 0.0,
    "INFO": 5.0,
    "LOW": 18.0,
    "MEDIUM": 45.0,
    "HIGH": 72.0,
    "CRITICAL": 92.0,
}

# Classification thresholds (strictly documented)
MIN_COVERAGE_PCT_FOR_SCORING = 35.0
MIN_AVAILABLE_DIMENSIONS_FOR_SCORING = 2

CLASSIFICATION_THRESHOLDS: Dict[str, Tuple[float, float]] = {
    "LOW": (0.0, 29.99),
    "MODERATE": (30.0, 54.99),
    "HIGH": (55.0, 74.99),
    "CRITICAL": (75.0, 100.0),
}

# Confidence level thresholds (separate from risk score)
CONFIDENCE_THRESHOLDS: Dict[str, Tuple[float, float]] = {
    "LOW": (0.0, 44.99),
    "MODERATE": (45.0, 74.99),
    "HIGH": (75.0, 100.0),
}


def classify_risk_score(
    score: float | None,
    *,
    coverage_pct: float,
    available_dimensions_count: int,
) -> str:
    if (
        score is None
        or coverage_pct < MIN_COVERAGE_PCT_FOR_SCORING
        or available_dimensions_count < MIN_AVAILABLE_DIMENSIONS_FOR_SCORING
    ):
        return "INSUFFICIENT_DATA"
    if score >= 75.0:
        return "CRITICAL"
    if score >= 55.0:
        return "HIGH"
    if score >= 30.0:
        return "MODERATE"
    return "LOW"


def classify_confidence(confidence_score: float) -> str:
    if confidence_score >= 75.0:
        return "HIGH"
    if confidence_score >= 45.0:
        return "MODERATE"
    return "LOW"
