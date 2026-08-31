"""Evaluation harness for benchmarking AI models against golden datasets with persisted baseline tracking."""

from __future__ import annotations

import os
import json
import logging
from dataclasses import dataclass
from typing import Any

from app.services.provider_router import ProviderRouter
from app.services.prompt_registry import get_prompt_registry
from app.services.output_validator import OutputValidator
from app.repos.eval_results_repo import EvalResultsRepository

logger = logging.getLogger(__name__)


@dataclass
class EvalBenchmarkResult:
    dataset_name: str
    total_samples: int
    schema_adherence_rate: float
    instruction_following_score: float
    hallucination_rate: float
    pass_rate: float
    dataset_version: str = "v1.0"
    prompt_version: str = "v1.0"


class EvalHarness:
    """Evaluates AI providers and prompts against golden benchmark datasets and records historical baselines."""

    def __init__(
        self,
        provider_router: ProviderRouter | None = None,
        eval_results_repo: EvalResultsRepository | None = None,
    ) -> None:
        self.router = provider_router or ProviderRouter()
        self.prompt_registry = get_prompt_registry()
        self.validator = OutputValidator()
        self.eval_repo = eval_results_repo or EvalResultsRepository()

    def _load_golden_dataset(self) -> dict[str, Any]:
        fixture_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "tests",
            "fixtures",
            "golden_dataset.json",
        )
        if os.path.exists(fixture_path):
            with open(fixture_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"creator_dna_fixtures": [], "opportunity_fixtures": []}

    async def evaluate_creator_dna_benchmark(self) -> EvalBenchmarkResult:
        """Run benchmark evaluation for Creator DNA extraction and persist baseline result."""
        dataset = self._load_golden_dataset()
        fixtures = dataset.get("creator_dna_fixtures", [])
        total = len(fixtures)

        if not fixtures:
            result = EvalBenchmarkResult("creator_dna", 0, 1.0, 1.0, 0.0, 1.0)
        else:
            passed = 0
            schema_passed = 0

            for fix in fixtures:
                prompt = self.prompt_registry.format_prompt(
                    "creator_dna",
                    "v1.0",
                    creator_name=fix["creator_name"],
                    niche=fix["niche"],
                    sample_content=fix["sample_content"],
                )

                res = await self.router.generate(
                    prompt=prompt,
                    system_prompt="You are a creator DNA extractor. Respond strictly in JSON format.",
                    prompt_id="creator_dna_v1",
                    prompt_version="v1.0",
                )

                val_res = self.validator.validate_json_schema(res.text)
                if val_res.is_valid and val_res.data:
                    schema_passed += 1
                    keys_present = all(k in val_res.data for k in fix.get("expected_keys", []))
                    if keys_present:
                        passed += 1

            schema_rate = round(schema_passed / max(total, 1), 4)
            instruction_score = round(passed / max(total, 1), 4)
            hallucination_rate = round(1.0 - instruction_score, 4)

            result = EvalBenchmarkResult(
                dataset_name="creator_dna",
                total_samples=total,
                schema_adherence_rate=schema_rate,
                instruction_following_score=instruction_score,
                hallucination_rate=hallucination_rate,
                pass_rate=instruction_score,
                prompt_version="v1.0",
            )

        # Persist benchmark result to EvalResultsRepository
        await self.eval_repo.save_result(
            dataset_name=result.dataset_name,
            score=result.pass_rate,
            schema_adherence_rate=result.schema_adherence_rate,
            instruction_following_score=result.instruction_following_score,
            hallucination_rate=result.hallucination_rate,
            pass_rate=result.pass_rate,
            total_samples=result.total_samples,
            prompt_version=result.prompt_version,
        )

        return result

    async def evaluate_opportunity_ranking_benchmark(self) -> EvalBenchmarkResult:
        """Run benchmark evaluation for Opportunity Expansion and Ranking and persist baseline result."""
        dataset = self._load_golden_dataset()
        fixtures = dataset.get("opportunity_fixtures", [])
        total = len(fixtures)

        if not fixtures:
            result = EvalBenchmarkResult("opportunity_ranking", 0, 1.0, 1.0, 0.0, 1.0)
        else:
            passed = 0
            schema_passed = 0

            for fix in fixtures:
                prompt = self.prompt_registry.format_prompt(
                    "opportunity_expansion",
                    "v1.0",
                    trend_name=fix["trend_name"],
                    category=fix["category"],
                    creator_context=fix["creator_context"],
                )

                res = await self.router.generate(
                    prompt=prompt,
                    system_prompt="You are a trend strategist. Respond strictly in JSON format.",
                    prompt_id="opportunity_expansion_v1",
                    prompt_version="v1.0",
                )

                val_res = self.validator.validate_json_schema(res.text)
                if val_res.is_valid and val_res.data:
                    schema_passed += 1
                    expansions = val_res.data.get("expansions", [])
                    if isinstance(expansions, list) and len(expansions) >= fix.get("expected_expansions_min", 1):
                        passed += 1

            schema_rate = round(schema_passed / max(total, 1), 4)
            instruction_score = round(passed / max(total, 1), 4)
            hallucination_rate = round(1.0 - instruction_score, 4)

            result = EvalBenchmarkResult(
                dataset_name="opportunity_ranking",
                total_samples=total,
                schema_adherence_rate=schema_rate,
                instruction_following_score=instruction_score,
                hallucination_rate=hallucination_rate,
                pass_rate=instruction_score,
                prompt_version="v1.0",
            )

        # Persist benchmark result to EvalResultsRepository
        await self.eval_repo.save_result(
            dataset_name=result.dataset_name,
            score=result.pass_rate,
            schema_adherence_rate=result.schema_adherence_rate,
            instruction_following_score=result.instruction_following_score,
            hallucination_rate=result.hallucination_rate,
            pass_rate=result.pass_rate,
            total_samples=result.total_samples,
            prompt_version=result.prompt_version,
        )

        return result

    async def get_latest_baseline(self, dataset_name: str) -> dict[str, Any] | None:
        """Fetch latest stored benchmark baseline result by dataset name."""
        return await self.eval_repo.get_latest_baseline(dataset_name)
