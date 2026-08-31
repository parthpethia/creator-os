"""Evaluation Results Repository.

Persists and queries historical AI evaluation benchmark runs, hallucination rates,
instruction-following scores, and baseline versioning metrics.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.repos.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)

# In-memory store fallback for test environment and offline runs
_in_memory_eval_results_store: list[dict[str, Any]] = []


class EvalResultsRepository:
    """Repository for persisting and retrieving AI eval benchmark baseline scores."""

    def __init__(self) -> None:
        raw_client = get_supabase_client()
        self.client = getattr(raw_client, "client", raw_client)


    async def save_result(
        self,
        dataset_name: str,
        score: float,
        schema_adherence_rate: float,
        instruction_following_score: float,
        hallucination_rate: float,
        pass_rate: float,
        total_samples: int = 0,
        dataset_version: str = "v1.0",
        prompt_version: str = "v1.0",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Save a new evaluation benchmark run result."""
        record_id = str(uuid4())
        timestamp_str = datetime.now(timezone.utc).isoformat()

        record = {
            "id": record_id,
            "dataset_name": dataset_name,
            "score": round(score, 4),
            "schema_adherence_rate": round(schema_adherence_rate, 4),
            "instruction_following_score": round(instruction_following_score, 4),
            "hallucination_rate": round(hallucination_rate, 4),
            "pass_rate": round(pass_rate, 4),
            "total_samples": total_samples,
            "dataset_version": dataset_version,
            "prompt_version": prompt_version,
            "created_at": timestamp_str,
            "metadata": metadata or {},
        }

        # Store in memory fallback
        _in_memory_eval_results_store.append(record)

        # Supabase persistence attempt
        if self.client:
            try:
                res = self.client.table("eval_benchmark_results").insert(record).execute()
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase insert for eval_benchmark_results failed (using memory store): %s", e)

        return record

    async def get_latest_baseline(self, dataset_name: str) -> dict[str, Any] | None:
        """Fetch the most recent evaluation baseline result for a given benchmark dataset."""
        matching = [r for r in _in_memory_eval_results_store if r.get("dataset_name") == dataset_name]
        if matching:
            return sorted(matching, key=lambda x: x.get("created_at", ""), reverse=True)[0]

        if self.client:
            try:
                res = (
                    self.client.table("eval_benchmark_results")
                    .select("*")
                    .eq("dataset_name", dataset_name)
                    .order("created_at", desc=True)
                    .limit(1)
                    .execute()
                )
                if res.data:
                    return res.data[0]
            except Exception as e:
                logger.warning("Supabase get_latest_baseline failed: %s", e)

        return None

    async def list_results(self, dataset_name: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """List historical eval benchmark results."""
        results = _in_memory_eval_results_store
        if dataset_name:
            results = [r for r in results if r.get("dataset_name") == dataset_name]

        sorted_res = sorted(results, key=lambda x: x.get("created_at", ""), reverse=True)[:limit]
        if sorted_res:
            return sorted_res

        if self.client:
            try:
                query = self.client.table("eval_benchmark_results").select("*")
                if dataset_name:
                    query = query.eq("dataset_name", dataset_name)
                res = query.order("created_at", desc=True).limit(limit).execute()
                if res.data:
                    return res.data
            except Exception as e:
                logger.warning("Supabase list_results failed: %s", e)

        return []
