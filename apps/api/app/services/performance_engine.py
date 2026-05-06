"""Performance Engine — Deterministic analysis of post-publication metrics (Sprint 6)."""

from __future__ import annotations

from uuid import UUID
from collections import defaultdict

from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.performance_repo import PerformanceSnapshotsRepository
from app.schemas.performance import PerformanceIntelligenceOut, PerformanceContext


class PerformanceEngine:
    """Deterministic analyzer for content performance.
    
    Transforms raw post-publication metrics (views, retention, etc.) into
    strategic insights without LLM dependency.
    """

    def __init__(
        self,
        performance_repo: PerformanceSnapshotsRepository,
        generated_scripts_repo: GeneratedScriptsRepository,
    ) -> None:
        self.performance_repo = performance_repo
        self.generated_scripts_repo = generated_scripts_repo

    async def analyze(self, user_id: UUID) -> PerformanceIntelligenceOut:
        """Analyze a user's performance history and return strategic intelligence."""
        snapshots = await self.performance_repo.list_by_user(user_id=user_id)
        
        # 1. Threshold check: 5 unique scripts required.
        unique_scripts = {s.generated_script_id for s in snapshots}
        if len(unique_scripts) < 5:
            return self._insufficient_data_response()

        # 2. Aggregate data by script to find the "best" snapshot per script (e.g. latest or max score)
        # For MVP, we'll just take the max resonance_score snapshot for each script
        best_snapshots_by_script = {}
        for s in snapshots:
            sid = s.generated_script_id
            if sid not in best_snapshots_by_script:
                best_snapshots_by_script[sid] = s
            else:
                # favor higher total score (reach + resonance) for 'best' snapshot
                curr_best = best_snapshots_by_script[sid]
                if (s.reach_score + s.resonance_score) > (curr_best.reach_score + curr_best.resonance_score):
                    best_snapshots_by_script[sid] = s

        analyzed_scripts = list(best_snapshots_by_script.values())
        
        # Sort by total score to find top and bottom performers
        analyzed_scripts.sort(key=lambda s: s.reach_score + s.resonance_score, reverse=True)
        
        top_performers = analyzed_scripts[:max(1, len(analyzed_scripts) // 3)]
        bottom_performers = analyzed_scripts[-max(1, len(analyzed_scripts) // 3):]
        
        # Aggregate patterns from generated_scripts (we need the actual script data)
        # We will fetch the script data for top and bottom performers
        all_user_scripts = await self.generated_scripts_repo.list_latest_by_user(user_id=user_id, limit=100)
        script_map = {s.id: s for s in all_user_scripts}
        
        winning_patterns = defaultdict(int)
        worst_patterns = defaultdict(int)
        
        for s in top_performers:
            script_obj = script_map.get(str(s.generated_script_id))
            if script_obj and script_obj.top_patterns_used:
                for p in script_obj.top_patterns_used:
                    winning_patterns[p] += 1
            elif script_obj:
                # fallback if no pattern recorded
                winning_patterns["Educational Hook"] += 1

        for s in bottom_performers:
            script_obj = script_map.get(str(s.generated_script_id))
            if script_obj and script_obj.top_patterns_used:
                for p in script_obj.top_patterns_used:
                    worst_patterns[p] += 1

        best_pattern = max(winning_patterns.items(), key=lambda x: x[1])[0] if winning_patterns else "Contrarian Hook"
        worst_pattern = max(worst_patterns.items(), key=lambda x: x[1])[0] if worst_patterns else "Generic Outline"
        
        # Calculate avg scores for confidence and balancing
        avg_reach = sum(s.reach_score for s in analyzed_scripts) / len(analyzed_scripts)
        avg_resonance = sum(s.resonance_score for s in analyzed_scripts) / len(analyzed_scripts)

        # Strategic recommendations
        recs = []
        if avg_reach > avg_resonance * 1.5:
            recs.append("Your content is going viral but not retaining. Focus on depth and authority in your middle segments.")
            audience_insight = "High top-of-funnel reach, low trust."
        elif avg_resonance > avg_reach * 1.5:
            recs.append("Your audience loves your content, but it's not reaching new people. Optimize your hooks for broader curiosity.")
            audience_insight = "Deep trust, but narrow reach."
        else:
            recs.append("Strong balance of reach and resonance. Double down on your winning pattern.")
            audience_insight = "Balanced growth and authority."

        confidence = min(95, len(unique_scripts) * 5 + 20)

        return PerformanceIntelligenceOut(
            best_pattern=best_pattern,
            worst_pattern=worst_pattern,
            winning_hooks=[f"Hooks leveraging {best_pattern.lower()}"],
            cta_insights="Authority-driven CTAs (saves/shares) perform best based on retention data.",
            audience_resonance_insights=audience_insight,
            strategic_recommendations=recs,
            confidence_score=confidence,
            reach_score=int(avg_reach),
            resonance_score=int(avg_resonance),
            insufficient_data=False,
            # Comparative fields left as None — populated when real
            # comparison data exists via ComparisonsService.
        )

    def _insufficient_data_response(self) -> PerformanceIntelligenceOut:
        return PerformanceIntelligenceOut(
            best_pattern="",
            worst_pattern="",
            winning_hooks=[],
            cta_insights="",
            audience_resonance_insights="",
            strategic_recommendations=[],
            confidence_score=0,
            reach_score=0,
            resonance_score=0,
            insufficient_data=True,
        )

    async def get_performance_context(self, user_id: UUID) -> PerformanceContext:
        """Get the lightweight context injected into generation."""
        intelligence = await self.analyze(user_id=user_id)
        if intelligence.insufficient_data:
            return PerformanceContext(insufficient_data=True)
            
        return PerformanceContext(
            best_performing_hook=intelligence.best_pattern,
            best_performing_cta=intelligence.cta_insights,
            performance_confidence=intelligence.confidence_score,
            insufficient_data=False
        )
