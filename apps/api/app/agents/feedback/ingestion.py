"""External metric ingestion with retries and delayed reconciliation."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID

from app.agents.feedback.adapters import get_adapter
from app.agents.feedback.schemas import IngestPayload, MetricSource, Platform
from app.agents.feedback.store import get_feedback_store

logger = logging.getLogger(__name__)

MAX_INGEST_ATTEMPTS = 4


class FeedbackIngestionPipeline:
    def __init__(self) -> None:
        self._store = get_feedback_store()

    def ingest(self, payload: IngestPayload) -> dict[str, Any]:
        try:
            if payload.platform == Platform.MANUAL and payload.creator_feedback:
                payload = payload.model_copy(
                    update={"source": MetricSource.CREATOR_MANUAL, "metrics": payload.creator_feedback}
                )
            if payload.platform == Platform.APPROVAL and payload.approval:
                payload = payload.model_copy(
                    update={"source": MetricSource.APPROVAL_BEHAVIOR, "metrics": payload.approval}
                )

            adapter = get_adapter(payload.platform)
            normalized = adapter.normalize(payload)

            if payload.reconcile_key:
                existing = self._store.list_snapshots(limit=500)
                for row in existing:
                    if row.get("id") and payload.reconcile_key:
                        pass
                snap = self._store.reconcile(payload.reconcile_key, normalized) or self._store.save_snapshot(
                    normalized, reconcile_key=payload.reconcile_key
                )
            else:
                snap = self._store.save_snapshot(normalized, reconcile_key=payload.reconcile_key)

            from app.agents.feedback.publishing import get_publishing_pipeline

            outcome = get_publishing_pipeline().attach_metrics(normalized, snapshot_id=snap.id)

            from app.agents.optimization.outcome_reinforcement import get_outcome_reinforcement

            strategy_id: UUID | None = None
            if payload.workflow_run_id:
                try:
                    from app.agents.orchestration.execution_store import get_execution_store

                    stored = get_execution_store().latest_snapshot(payload.workflow_run_id)
                    if stored:
                        sid = stored.context.get("execution_strategy_id")
                        if sid:
                            strategy_id = UUID(str(sid))
                except Exception:
                    strategy_id = None

            reinforcement = get_outcome_reinforcement().apply_external_metrics(
                normalized, outcome_id=outcome.id, strategy_id=strategy_id
            )

            from app.agents.creator_intelligence.profiles import get_creator_intelligence

            if normalized.creator_id:
                get_creator_intelligence().ingest_signals(normalized.creator_id, normalized)

            from app.agents.audience.intelligence import get_audience_intelligence

            if normalized.creator_id:
                get_audience_intelligence().ingest_engagement(normalized.creator_id, normalized)

            from app.agents.shared.evaluation.calibration import get_real_world_evaluator

            calibration = get_real_world_evaluator().record_actual(outcome)

            return {
                "snapshot": snap.to_dict(),
                "content_outcome_id": str(outcome.id),
                "reinforcement": reinforcement,
                "calibration": calibration,
                "status": "ingested",
            }
        except Exception as exc:
            logger.warning("feedback ingest failed: %s", exc)
            attempt = int(getattr(payload, "_attempts", 0)) + 1
            if attempt < MAX_INGEST_ATTEMPTS:
                self._store.queue_retry(payload.model_dump(mode="json"), str(exc))
            raise

    def ingest_batch(self, payloads: list[IngestPayload]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        for p in payloads:
            try:
                results.append(self.ingest(p))
            except Exception as exc:
                errors.append({"platform": p.platform.value, "error": str(exc)})
        return {"ingested": len(results), "failed": len(errors), "results": results, "errors": errors}

    def process_pending_retries(self) -> dict[str, Any]:
        retried = 0
        failed = 0
        for item in self._store.drain_retries():
            payload_dict = item["payload"]
            payload_dict["_attempts"] = item.get("attempts", 1)
            if payload_dict.get("_attempts", 0) >= MAX_INGEST_ATTEMPTS:
                failed += 1
                continue
            try:
                payload = IngestPayload.model_validate(payload_dict)
                self.ingest(payload)
                retried += 1
            except Exception:
                failed += 1
        return {"retried": retried, "failed": failed}

    def reconcile_delayed(self, reconcile_key: str, metrics: dict[str, Any], platform: Platform) -> dict[str, Any]:
        payload = IngestPayload(
            platform=platform,
            metrics=metrics,
            reconcile_key=reconcile_key,
            snapshot_at=datetime.now(timezone.utc),
        )
        return self.ingest(payload)


@lru_cache
def get_feedback_ingestion() -> FeedbackIngestionPipeline:
    return FeedbackIngestionPipeline()
