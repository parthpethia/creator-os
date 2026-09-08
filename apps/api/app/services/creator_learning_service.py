"""Closed-Loop Creator Learning Service.

Collects observations, computes baselines, detects positive and negative patterns,
calculates transparent confidence, generates auditable learning proposals, and updates
Creator DNA versions upon creator approval.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.repos.creator_learning_runs_repo import CreatorLearningRunsRepository
from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.evidence_repo import EvidenceRepository
from app.repos.learning_proposal_repo import LearningProposalRepository
from app.repos.pattern_repo import PatternRepository
from app.services.evidence_engine import EvidenceEngine

logger = logging.getLogger(__name__)


class CreatorLearningService:
    """Service orchestrating evidence synthesis, pattern detection, and DNA learning."""

    def __init__(
        self,
        evidence_engine: EvidenceEngine | None = None,
        evidence_repo: EvidenceRepository | None = None,
        pattern_repo: PatternRepository | None = None,
        proposal_repo: LearningProposalRepository | None = None,
        profiles_repo: CreatorProfilesRepository | None = None,
        runs_repo: CreatorLearningRunsRepository | None = None,
    ) -> None:
        self.evidence_engine = evidence_engine or EvidenceEngine()
        self.evidence_repo = evidence_repo or EvidenceRepository()
        self.pattern_repo = pattern_repo or PatternRepository()
        self.proposal_repo = proposal_repo or LearningProposalRepository()
        self.profiles_repo = profiles_repo or CreatorProfilesRepository()
        self.runs_repo = runs_repo or CreatorLearningRunsRepository()

    @staticmethod
    def _calculate_median(values: list[float]) -> float:
        if not values:
            return 0.0
        s = sorted(values)
        n = len(s)
        if n % 2 == 0:
            return (s[n // 2 - 1] + s[n // 2]) / 2.0
        return s[n // 2]

    def detect_patterns_from_evidence(
        self,
        user_id: UUID,
        evidence_list: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Group evidence deterministically by feature key and evaluate patterns across reach, views, and saves."""
        grouped: dict[str, list[dict[str, Any]]] = {}

        for ev in evidence_list:
            meta = ev.get("metadata") or {}
            features = meta.get("features") or {}

            # Keys to group by
            hook = features.get("hook_type")
            if hook and hook != "STATEMENT":
                key = f"hook:{hook.lower()}"
                grouped.setdefault(key, []).append(ev)

            topic = features.get("topic")
            if topic and topic != "general":
                key = f"topic:{topic.lower()}"
                grouped.setdefault(key, []).append(ev)

            fmt = features.get("format")
            if fmt:
                key = f"format:{fmt.lower()}"
                grouped.setdefault(key, []).append(ev)

            duration = features.get("duration_bucket")
            if duration and duration != "unknown":
                key = f"duration:{duration}"
                grouped.setdefault(key, []).append(ev)

        detected_patterns: list[dict[str, Any]] = []

        for p_key, items in grouped.items():
            p_type_raw, p_name = p_key.split(":", 1)
            p_type = p_type_raw.upper()

            reach_ratios = []
            view_ratios = []
            save_ratios = []
            retention_diffs = []
            evidence_ids = []
            source_content_ids = []

            for it in items:
                evidence_ids.append(str(it.get("id")))
                source_content_ids.append(str(it.get("source_id")))
                metric = it.get("metric")
                comp_val = it.get("comparison_value")

                if metric == "reach" and comp_val is not None:
                    reach_ratios.append(float(comp_val))
                elif metric == "views" and comp_val is not None:
                    view_ratios.append(float(comp_val))
                elif metric == "saves" and comp_val is not None:
                    save_ratios.append(float(comp_val))
                elif metric == "retention" and comp_val is not None:
                    retention_diffs.append(float(comp_val))

            unique_content = list(set(source_content_ids))
            obs_count = len(unique_content)

            # Prioritize reach ratios for Instagram, falling back to views or saves
            primary_ratios = reach_ratios if reach_ratios else (view_ratios if view_ratios else save_ratios)
            metric_used = "reach" if reach_ratios else ("views" if view_ratios else ("saves" if save_ratios else "retention"))

            median_ratio = self._calculate_median(primary_ratios) if primary_ratios else 1.0
            median_ret_diff = self._calculate_median(retention_diffs) if retention_diffs else 0.0

            # Determine direction & strength
            if median_ratio >= 1.15 or median_ret_diff >= 5.0:
                direction = "POSITIVE"
                strength = round(median_ratio, 2)
            elif median_ratio <= 0.85 or median_ret_diff <= -5.0:
                direction = "NEGATIVE"
                strength = round(median_ratio, 2)
            else:
                direction = "NEUTRAL"
                strength = 1.0

            # Time-based decay / trend check:
            # If there are 6+ observations and the latest half are significantly lower, mark WEAKENING
            is_decaying = False
            if len(primary_ratios) >= 6:
                recent_half = primary_ratios[:len(primary_ratios)//2]
                older_half = primary_ratios[len(primary_ratios)//2:]
                recent_med = self._calculate_median(recent_half)
                older_med = self._calculate_median(older_half)
                if older_med >= 1.20 and recent_med < 1.0:
                    is_decaying = True

            # Signal state & Confidence
            # Sample weight: scales from 0.3 at 3 samples to 1.0 at 10+ samples
            sample_weight = min(1.0, obs_count / 10.0)

            # Consistency: fraction of observations matching direction
            sample_size = len(primary_ratios) or obs_count
            if direction == "POSITIVE":
                matching = sum(1 for r in primary_ratios if r >= 1.0)
            elif direction == "NEGATIVE":
                matching = sum(1 for r in primary_ratios if r < 1.0)
            else:
                matching = sample_size
            consistency = matching / sample_size if sample_size > 0 else 0.5

            # Effect strength
            effect_strength = min(1.0, abs(strength - 1.0) / 0.5)

            # Bounded confidence: Never fake 1.0 / 99%
            raw_conf = sample_weight * consistency * (0.5 + 0.5 * effect_strength)
            confidence = round(max(0.15, min(0.95, raw_conf)), 2)

            if is_decaying:
                status = "WEAKENING"
            elif obs_count < 3:
                status = "EMERGING"  # Early signal / Insufficient data
            elif obs_count < 8:
                status = "OBSERVED"
            else:
                status = "STRONG" if confidence >= 0.65 else "OBSERVED"

            # Transparent statement referencing actual measured metrics
            human_name = p_name.replace("_", " ").title()
            if direction == "POSITIVE":
                if primary_ratios and median_ratio > 1.0:
                    pct = int(round((median_ratio - 1.0) * 100))
                    statement = f"{human_name} content outperforms your baseline {metric_used} by +{pct}% ({obs_count} measured posts)."
                elif retention_diffs:
                    statement = f"{human_name} content increases retention by +{round(median_ret_diff, 1)} percentage points across {obs_count} posts."
                else:
                    statement = f"{human_name} content shows consistent positive performance across {obs_count} posts."
            elif direction == "NEGATIVE":
                pct = int(round((1.0 - median_ratio) * 100)) if median_ratio < 1.0 else 25
                statement = f"{human_name} content underperforms your baseline by -{pct}% {metric_used} across {obs_count} posts."
            else:
                statement = f"{human_name} content performs near your baseline across {obs_count} posts."

            pattern_data = {
                "user_id": user_id,
                "pattern_type": p_type,
                "pattern_key": p_key,
                "statement": statement,
                "direction": direction,
                "strength": strength,
                "confidence": confidence,
                "observation_count": obs_count,
                "status": status,
                "evidence_ids": evidence_ids,
                "source_content_ids": list(set(source_content_ids)),
                "platform": "instagram" if reach_ratios else "all",
                "metadata": {
                    "median_ratio": median_ratio,
                    "metric_used": metric_used,
                    "median_retention_diff": median_ret_diff,
                    "consistency": round(consistency, 2),
                    "is_decaying": is_decaying,
                },
            }
            detected_patterns.append(pattern_data)

        return detected_patterns

    async def generate_proposals_for_patterns(
        self,
        user_id: UUID,
        patterns: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Generate learning proposals for strong or high-confidence observed patterns requiring creator review."""
        created_proposals = []

        for pat in patterns:
            status = pat.get("status")
            confidence = pat.get("confidence", 0.0)
            direction = pat.get("direction")
            obs_count = pat.get("observation_count", 0)

            # Generate proposals for strong or high confidence observed patterns
            if (status == "STRONG" or (status == "OBSERVED" and confidence >= 0.60)) and obs_count >= 3:
                pat_id = pat.get("id")
                if pat_id:
                    already_has_pending = await self.proposal_repo.has_pending_for_pattern(user_id, pat_id)
                    if already_has_pending:
                        continue

                human_name = pat["pattern_key"].split(":", 1)[1].replace("_", " ").title()
                ptype_lower = pat['pattern_type'].lower()
                metric_name = pat.get("metadata", {}).get("metric_used", "reach")

                if direction == "POSITIVE":
                    lift_pct = int(round((pat['strength'] - 1.0) * 100))
                    proposal_text = f"CreatorOS detected that {human_name} ({ptype_lower}) is outperforming your median baseline by +{lift_pct}% {metric_name} across {obs_count} posts. Would you like to prioritize this in future idea generation?"
                    suggested_action = f"Prioritize {human_name} in Creator DNA strategy."
                else:
                    proposal_text = f"CreatorOS detected that {human_name} ({ptype_lower}) is underperforming your median baseline ({pat['strength']}× {metric_name} across {obs_count} posts). Would you like to reduce similar recommendations?"
                    suggested_action = f"Deprioritize {human_name} in Creator DNA strategy."

                proposal = await self.proposal_repo.create(
                    user_id=user_id,
                    proposal_data={
                        "pattern_id": pat_id,
                        "proposal_text": proposal_text,
                        "suggested_action": suggested_action,
                        "status": "PENDING",
                        "evidence_summary": {
                            "pattern_key": pat["pattern_key"],
                            "direction": direction,
                            "strength": pat["strength"],
                            "confidence": pat["confidence"],
                            "observation_count": obs_count,
                            "statement": pat["statement"],
                        },
                    },
                )
                created_proposals.append(proposal)

        return created_proposals

    async def approve_proposal(self, user_id: UUID, proposal_id: UUID | str) -> dict[str, Any] | None:
        """Approve a learning proposal, update Creator profile and persist a new Creator DNA version."""
        proposal = await self.proposal_repo.approve(user_id=user_id, proposal_id=proposal_id)
        if not proposal:
            return None

        # Fetch current profile
        profile = await self.profiles_repo.get_by_user(user_id)
        if not profile:
            return {"proposal": proposal, "updated_profile": None, "new_version": 1}

        ev_summary = proposal.get("evidence_summary") or {}
        pattern_key = ev_summary.get("pattern_key", "")
        direction = ev_summary.get("direction", "POSITIVE")

        # Update profile attributes based on approved pattern
        if pattern_key.startswith("hook:"):
            hook_name = pattern_key.split(":", 1)[1].title()
            if direction == "POSITIVE" and hook_name not in profile.hook_style_patterns:
                profile.hook_style_patterns.append(hook_name)
        elif pattern_key.startswith("topic:"):
            topic_name = pattern_key.split(":", 1)[1].title()
            if direction == "POSITIVE" and topic_name not in profile.content_pillars:
                profile.content_pillars.append(topic_name)
            elif direction == "NEGATIVE" and topic_name not in profile.avoid_words:
                profile.avoid_words.append(topic_name)

        # Update strategic strengths & summary
        new_strength_note = ev_summary.get("statement") or proposal.get("proposal_text")
        if direction == "POSITIVE" and new_strength_note not in profile.strategic_strengths:
            profile.strategic_strengths.append(new_strength_note)
        elif direction == "NEGATIVE" and new_strength_note not in profile.opportunity_gaps:
            profile.opportunity_gaps.append(new_strength_note)

        # Increment confidence based on verified evidence
        profile.confidence_score = min(98, max(profile.confidence_score, int(ev_summary.get("confidence", 0.7) * 100)))

        # Save new version to database
        updated_profile = await self.profiles_repo.save_new_version(user_id=user_id, profile=profile)
        return {
            "proposal": proposal,
            "updated_profile": updated_profile,
            "new_version": updated_profile.profile_version,
        }

    async def dismiss_proposal(self, user_id: UUID, proposal_id: UUID | str) -> dict[str, Any] | None:
        """Dismiss a learning proposal without modifying DNA."""
        return await self.proposal_repo.dismiss(user_id=user_id, proposal_id=proposal_id)

    async def run_learning_loop(self, user_id: UUID) -> dict[str, Any]:
        """Execute full idempotent learning run for a creator."""
        run = await self.runs_repo.start_run(user_id)
        run_id = run["id"]

        try:
            # 1. Generate & persist evidence from performance snapshots
            evidence_items = await self.evidence_engine.generate_and_persist_evidence_for_user(user_id)

            # If no new evidence was generated, fetch existing evidence to evaluate patterns
            if not evidence_items:
                evidence_items = await self.evidence_repo.list_by_user(user_id, limit=200)

            # 2. Detect patterns
            detected_patterns = self.detect_patterns_from_evidence(user_id, evidence_items)

            # 3. Persist patterns idempotently
            saved_patterns = await self.pattern_repo.bulk_upsert(user_id, detected_patterns)

            # 4. Generate learning proposals
            proposals = await self.generate_proposals_for_patterns(user_id, saved_patterns)

            # 5. Complete run
            await self.runs_repo.complete_run(
                user_id=user_id,
                run_id=run_id,
                observations_processed=len(evidence_items),
                patterns_created=len(saved_patterns),
                patterns_updated=0,
                proposals_created=len(proposals),
                status="COMPLETED",
            )

            return {
                "run_id": run_id,
                "status": "COMPLETED",
                "observations_count": len(evidence_items),
                "patterns_count": len(saved_patterns),
                "proposals_count": len(proposals),
                "patterns": saved_patterns,
                "proposals": proposals,
            }
        except Exception as exc:
            logger.error("Learning run failed for %s: %s", user_id, exc, exc_info=True)
            await self.runs_repo.complete_run(
                user_id=user_id,
                run_id=run_id,
                observations_processed=0,
                patterns_created=0,
                patterns_updated=0,
                proposals_created=0,
                status="FAILED",
                error_message=str(exc),
            )
            return {
                "run_id": run_id,
                "status": "FAILED",
                "error": str(exc),
            }
