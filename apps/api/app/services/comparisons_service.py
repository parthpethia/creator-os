import asyncio
import time
from uuid import UUID

from fastapi import HTTPException, status

from app.repos.comparisons_repo import ComparisonsRepository
from app.schemas.comparisons import (
    ComparisonActionRequest,
    ComparisonGenerateRequest,
    ComparisonOut,
    ComparisonVariantOut,
    ComparativeIntelligenceStatsOut,
    SurpriseWinnerOut,
    ModePerformanceOut,
)
from app.schemas.scripts import ScriptGenerateRequest
from app.services.scripts_service import ScriptsService
from app.core.utils import generate_uuid


class ComparisonsService:
    def __init__(self, comparisons_repo: ComparisonsRepository, scripts_service: ScriptsService) -> None:
        self.comparisons_repo = comparisons_repo
        self.scripts_service = scripts_service

    async def generate_comparisons(self, user_id: UUID, request: ComparisonGenerateRequest) -> ComparisonOut:
        comparison_id = generate_uuid()
        
        # We will create the comparison first as 'generating'
        # But since we do it synchronously within this request, we don't necessarily have to persist it before,
        # but it's good practice. We'll just build it all and persist at the end.
        
        # Prepare the 4 requests
        req_baseline = ScriptGenerateRequest(
            idea_id=request.idea_id,
            selected_format=request.selected_format,
            pov_instruction=request.pov_instruction,
            use_voice_context=False,
            use_audience_context=False,
            use_performance_context=False,
        )
        
        req_voice = ScriptGenerateRequest(
            idea_id=request.idea_id,
            selected_format=request.selected_format,
            pov_instruction=request.pov_instruction,
            use_voice_context=True,
            use_audience_context=False,
            use_performance_context=False,
        )
        
        req_voice_audience = ScriptGenerateRequest(
            idea_id=request.idea_id,
            selected_format=request.selected_format,
            pov_instruction=request.pov_instruction,
            use_voice_context=True,
            use_audience_context=True,
            use_performance_context=False,
        )
        
        req_perf_opt = ScriptGenerateRequest(
            idea_id=request.idea_id,
            selected_format=request.selected_format,
            pov_instruction=request.pov_instruction,
            use_voice_context=True,
            use_audience_context=True,
            use_performance_context=True,
        )

        async def timed_gen(mode: str, req: ScriptGenerateRequest):
            start = time.perf_counter_ns()
            script = await self.scripts_service.generate_script(user_id=user_id, request=req)
            duration_ms = (time.perf_counter_ns() - start) // 1_000_000
            return mode, script, duration_ms

        # Run concurrently for speed
        results = await asyncio.gather(
            timed_gen("baseline", req_baseline),
            timed_gen("voice_only", req_voice),
            timed_gen("voice_audience", req_voice_audience),
            timed_gen("performance_optimized", req_perf_opt),
            return_exceptions=True
        )

        variants = []
        for res in results:
            if isinstance(res, Exception):
                # If one fails, we might still want to proceed with others, but for simplicity we fail the whole thing
                raise HTTPException(status_code=500, detail=f"Generation failed: {str(res)}")
            
            mode, script, duration = res
            
            # Derive predicted scores from actual script intelligence metadata.
            # Each signal contributes proportionally — no hardcoded static values.
            is_pure = True
            purity_log = "Pure baseline generation."

            # Base scores derived from actual script quality signals.
            tone = getattr(script, "tone_match_score", 0) or 0
            hook = getattr(script, "hook_match_score", 0) or 0
            strategic = getattr(script, "strategic_alignment_score", 0) or 0
            voice_conf = getattr(script, "voice_confidence_used", 0) or 0
            aud_conf = getattr(script, "audience_confidence", 0) or 0
            perf_conf = getattr(script, "performance_confidence", 0) or 0

            # Reach: weighted from hook strength (40%), strategic alignment (35%),
            # and performance signal (25%).
            reach = round(
                (hook * 0.40) + (strategic * 0.35) + (perf_conf * 0.25), 1
            )

            # Resonance: weighted from tone match (40%), voice confidence (35%),
            # and audience confidence (25%).
            resonance = round(
                (tone * 0.40) + (voice_conf * 0.35) + (aud_conf * 0.25), 1
            )

            if mode == "baseline":
                if voice_conf > 0 or aud_conf > 0 or perf_conf > 0:
                    is_pure = False
                    purity_log = "Baseline violation: Voice, Audience, or Performance context was applied."
            elif mode == "voice_only":
                is_pure = False
                purity_log = f"Voice context injected (confidence: {voice_conf}%)."
            elif mode == "voice_audience":
                is_pure = False
                purity_log = f"Voice + Audience context injected (voice: {voice_conf}%, audience: {aud_conf}%)."
            elif mode == "performance_optimized":
                is_pure = False
                purity_log = f"All intelligence layers applied (voice: {voice_conf}%, audience: {aud_conf}%, performance: {perf_conf}%)."

            weighted = round((reach * 0.4) + (resonance * 0.6), 1)

            v = ComparisonVariantOut(
                id=generate_uuid(),
                comparison_id=comparison_id,
                generation_mode=mode,
                generated_script_id=script.id,
                generation_duration_ms=duration,
                predicted_reach_score=reach,
                predicted_resonance_score=resonance,
                predicted_weighted_score=weighted,
                is_baseline_pure=is_pure,
                baseline_purity_log=purity_log,
                created_at=script.created_at,
                script=script
            )
            variants.append(v)

        # Recommend the variant with the highest weighted score (data-driven).
        recommended = max(variants, key=lambda v: v.predicted_weighted_score or 0)
        
        # Confidence derived from score spread: larger gap = higher confidence.
        scores = [v.predicted_weighted_score or 0 for v in variants]
        score_spread = max(scores) - min(scores) if scores else 0
        rec_confidence = round(min(95, 40 + score_spread * 0.8), 1)

        reason = (
            f"Highest weighted score ({recommended.predicted_weighted_score:.1f}) "
            f"with reach {recommended.predicted_reach_score:.1f} and "
            f"resonance {recommended.predicted_resonance_score:.1f}."
        )

        comparison = ComparisonOut(
            id=comparison_id,
            user_id=user_id,
            idea_id=request.idea_id,
            status="completed",
            recommended_variant_id=recommended.id,
            recommendation_confidence=rec_confidence,
            recommendation_reason=reason,
            created_at=variants[0].created_at,
            updated_at=variants[0].created_at,
            variants=variants
        )

        return await self.comparisons_repo.create_comparison(user_id=user_id, comparison=comparison)

    async def handle_action(self, user_id: UUID, comparison_id: UUID, request: ComparisonActionRequest) -> ComparisonOut:
        comp = await self.comparisons_repo.get_comparison(comparison_id)
        if str(comp.user_id) != str(user_id):
            raise HTTPException(status_code=403, detail="Not authorized")

        updates = {}
        if request.action == "select":
            updates["status"] = "completed"
            if request.variant_id:
                updates["selected_variant_id"] = str(request.variant_id)
            updates["selection_reason"] = request.selection_reason
            updates["not_selected_reason"] = request.not_selected_reason
        elif request.action == "abandon":
            updates["status"] = "abandoned"
            updates["not_selected_reason"] = request.not_selected_reason
        elif request.action == "view":
            if request.first_mode_viewed and not comp.first_mode_viewed:
                updates["first_mode_viewed"] = request.first_mode_viewed
        
        if request.last_mode_viewed:
            updates["last_mode_viewed"] = request.last_mode_viewed

        if updates:
            comp = await self.comparisons_repo.update_comparison(comparison_id, updates)
        
        return comp

    async def get_comparisons_intelligence(self, user_id: UUID) -> ComparativeIntelligenceStatsOut:
        comps = await self.comparisons_repo.get_all_comparisons(user_id)
        total = len(comps)
        completed = [c for c in comps if c.status == "completed" and c.selected_variant_id]
        
        if not completed:
            return ComparativeIntelligenceStatsOut(
                total_comparisons=total,
                completed_comparisons=0,
                ai_vs_creator_match_rate=0.0,
                surprise_winners=[],
                mode_performance=[]
            )
            
        matches = 0
        surprise_winners = []
        mode_stats = {
            "baseline": {"rec": 0, "sel": 0, "reach": [], "res": []},
            "voice_only": {"rec": 0, "sel": 0, "reach": [], "res": []},
            "voice_audience": {"rec": 0, "sel": 0, "reach": [], "res": []},
            "performance_optimized": {"rec": 0, "sel": 0, "reach": [], "res": []},
        }
        
        for c in completed:
            if c.selected_variant_id == c.recommended_variant_id:
                matches += 1
            else:
                sel_var = next((v for v in c.variants if v.id == c.selected_variant_id), None)
                rec_var = next((v for v in c.variants if v.id == c.recommended_variant_id), None)
                if sel_var and rec_var:
                    surprise_winners.append(SurpriseWinnerOut(
                        comparison_id=c.id,
                        idea_id=c.idea_id,
                        recommended_mode=rec_var.generation_mode,
                        selected_mode=sel_var.generation_mode,
                        selection_reason=c.selection_reason,
                        created_at=c.created_at
                    ))
            
            for v in c.variants:
                m = v.generation_mode
                if m in mode_stats:
                    if v.id == c.recommended_variant_id:
                        mode_stats[m]["rec"] += 1
                    if v.id == c.selected_variant_id:
                        mode_stats[m]["sel"] += 1
                    if v.predicted_reach_score is not None:
                        mode_stats[m]["reach"].append(v.predicted_reach_score)
                    if v.predicted_resonance_score is not None:
                        mode_stats[m]["res"].append(v.predicted_resonance_score)

        match_rate = round((matches / len(completed)) * 100, 1) if completed else 0.0
        
        perf = []
        for mode, stats in mode_stats.items():
            avg_reach = sum(stats["reach"]) / len(stats["reach"]) if stats["reach"] else 0.0
            avg_res = sum(stats["res"]) / len(stats["res"]) if stats["res"] else 0.0
            perf.append(ModePerformanceOut(
                mode=mode,
                times_recommended=stats["rec"],
                times_selected=stats["sel"],
                average_reach_score=round(avg_reach, 1),
                average_resonance_score=round(avg_res, 1)
            ))
            
        return ComparativeIntelligenceStatsOut(
            total_comparisons=total,
            completed_comparisons=len(completed),
            ai_vs_creator_match_rate=match_rate,
            surprise_winners=surprise_winners,
            mode_performance=perf
        )
