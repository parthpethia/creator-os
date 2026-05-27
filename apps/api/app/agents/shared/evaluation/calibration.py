"""Predicted vs actual engagement calibration and drift detection."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

from app.agents.feedback.publishing import ContentOutcome


@dataclass
class AccuracyRecord:
    id: UUID
    content_outcome_id: UUID | None
    dimension: str
    predicted_score: float
    actual_score: float
    error: float
    calibration_delta: float | None
    drift_detected: bool
    reliability_score: float
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "content_outcome_id": str(self.content_outcome_id) if self.content_outcome_id else None,
            "dimension": self.dimension,
            "predicted_score": round(self.predicted_score, 4),
            "actual_score": round(self.actual_score, 4),
            "error": round(self.error, 4),
            "calibration_delta": round(self.calibration_delta, 4) if self.calibration_delta is not None else None,
            "drift_detected": self.drift_detected,
            "reliability_score": round(self.reliability_score, 4),
            "recorded_at": self.recorded_at.isoformat(),
        }


class RealWorldEvaluator:
    def __init__(self) -> None:
        self._records: deque[AccuracyRecord] = deque(maxlen=2000)
        self._calibration_offsets: dict[str, float] = {}
        self._bias_flags: dict[str, int] = {"over_predict": 0, "under_predict": 0}

    def record_actual(self, outcome: ContentOutcome) -> dict[str, Any]:
        actual = float(outcome.actual_engagement.get("score") or 0.0)
        predicted_eng = outcome.predicted_engagement or {}
        pred_eng = float(predicted_eng.get("engagement_score") or predicted_eng.get("overall_score") or 0.5)
        pred_eng = self._calibrate("engagement", pred_eng)

        rec = self._store(
            outcome_id=outcome.id,
            dimension="engagement",
            predicted=pred_eng,
            actual=actual,
        )

        if predicted_eng.get("virality_score") is not None:
            self._store(
                outcome_id=outcome.id,
                dimension="virality",
                predicted=float(predicted_eng["virality_score"]),
                actual=actual * 0.9,
            )

        return rec.to_dict()

    def _store(
        self,
        *,
        outcome_id: UUID,
        dimension: str,
        predicted: float,
        actual: float,
    ) -> AccuracyRecord:
        error = abs(predicted - actual)
        drift = self._detect_drift(dimension, predicted, actual)
        offset = self._calibration_offsets.get(dimension, 0.0)
        calibrated_pred = max(0.0, min(1.0, predicted - offset))

        if predicted > actual + 0.15:
            self._bias_flags["over_predict"] += 1
        elif actual > predicted + 0.15:
            self._bias_flags["under_predict"] += 1

        reliability = max(0.0, 1.0 - error)
        rec = AccuracyRecord(
            id=uuid4(),
            content_outcome_id=outcome_id,
            dimension=dimension,
            predicted_score=calibrated_pred,
            actual_score=actual,
            error=error,
            calibration_delta=offset,
            drift_detected=drift,
            reliability_score=reliability,
        )
        self._records.append(rec)
        self._self_calibrate(dimension)
        return rec

    def _detect_drift(self, dimension: str, predicted: float, actual: float) -> bool:
        recent = [r for r in self._records if r.dimension == dimension][-20:]
        if len(recent) < 8:
            return False
        avg_error = sum(r.error for r in recent) / len(recent)
        return avg_error > 0.22 or abs(predicted - actual) > avg_error * 1.8

    def _self_calibrate(self, dimension: str) -> None:
        recent = [r for r in self._records if r.dimension == dimension][-30:]
        if len(recent) < 5:
            return
        mean_signed = sum(r.predicted_score - r.actual_score for r in recent) / len(recent)
        self._calibration_offsets[dimension] = self._calibration_offsets.get(dimension, 0.0) * 0.7 + mean_signed * 0.3

    def _calibrate(self, dimension: str, predicted: float) -> float:
        offset = self._calibration_offsets.get(dimension, 0.0)
        return max(0.0, min(1.0, predicted - offset))

    def accuracy_report(self) -> dict[str, Any]:
        if not self._records:
            return {"sample_size": 0}
        errors = [r.error for r in self._records]
        drift_count = sum(1 for r in self._records if r.drift_detected)
        by_dim: dict[str, list[float]] = {}
        for r in self._records:
            by_dim.setdefault(r.dimension, []).append(r.error)
        return {
            "sample_size": len(self._records),
            "mean_absolute_error": sum(errors) / len(errors),
            "drift_rate": drift_count / len(self._records),
            "calibration_offsets": dict(self._calibration_offsets),
            "bias_flags": dict(self._bias_flags),
            "dimension_mae": {d: sum(v) / len(v) for d, v in by_dim.items()},
            "reliability_avg": sum(r.reliability_score for r in self._records) / len(self._records),
            "recent": [r.to_dict() for r in list(self._records)[-15:]],
        }


@lru_cache
def get_real_world_evaluator() -> RealWorldEvaluator:
    return RealWorldEvaluator()
