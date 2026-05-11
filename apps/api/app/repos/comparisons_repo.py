from uuid import UUID

from app.repos.supabase_client import SupabaseRepoClient, RepositoryError
from app.schemas.comparisons import ComparisonOut, ComparisonVariantOut


class ComparisonsRepository:
    def __init__(self, client: SupabaseRepoClient) -> None:
        self.client = client

    async def create_comparison(self, user_id: UUID, comparison: ComparisonOut) -> ComparisonOut:
        try:
            data = {
                "id": str(comparison.id),
                "user_id": str(user_id),
                "idea_id": str(comparison.idea_id),
                "status": comparison.status,
            }
            res = self.client.client.table("script_comparisons").insert(data).execute()
            if not res.data:
                raise RepositoryError("Failed to create comparison")
            row = res.data[0]
            
            # insert variants
            if comparison.variants:
                variants_data = []
                for v in comparison.variants:
                    variants_data.append({
                        "id": str(v.id),
                        "comparison_id": str(v.comparison_id),
                        "generation_mode": v.generation_mode,
                        "generated_script_id": str(v.generated_script_id) if v.generated_script_id else None,
                        "generation_duration_ms": v.generation_duration_ms,
                        "predicted_reach_score": v.predicted_reach_score,
                        "predicted_resonance_score": v.predicted_resonance_score,
                        "predicted_weighted_score": v.predicted_weighted_score,
                        "is_baseline_pure": v.is_baseline_pure,
                        "baseline_purity_log": v.baseline_purity_log,
                    })
                self.client.client.table("comparison_variants").insert(variants_data).execute()

            # update recommendation if present
            updates = {}
            if comparison.recommended_variant_id:
                updates["recommended_variant_id"] = str(comparison.recommended_variant_id)
                updates["recommendation_confidence"] = comparison.recommendation_confidence
                if comparison.recommendation_reason:
                    updates["recommendation_reason"] = comparison.recommendation_reason

            if comparison.selected_variant_id:
                updates["selected_variant_id"] = str(comparison.selected_variant_id)
            if comparison.selection_reason:
                updates["selection_reason"] = comparison.selection_reason
            if comparison.not_selected_reason:
                updates["not_selected_reason"] = comparison.not_selected_reason
            if comparison.first_mode_viewed:
                updates["first_mode_viewed"] = comparison.first_mode_viewed
            if comparison.last_mode_viewed:
                updates["last_mode_viewed"] = comparison.last_mode_viewed

            if updates:
                self.client.client.table("script_comparisons").update(updates).eq("id", str(comparison.id)).execute()

            return await self.get_comparison(comparison.id)
        except Exception as exc:
            raise RepositoryError(f"Database error: {exc}") from exc

    async def get_comparison(self, comparison_id: UUID) -> ComparisonOut:
        try:
            res = self.client.client.table("script_comparisons").select("*").eq("id", str(comparison_id)).single().execute()
            if not res.data:
                raise RepositoryError("Comparison not found")
            comp = res.data
            
            var_res = self.client.client.table("comparison_variants").select("*, generated_scripts(*)").eq("comparison_id", str(comparison_id)).execute()
            variants = []
            if var_res.data:
                from app.repos.generated_scripts_repo import GeneratedScriptsRepository
                script_repo = GeneratedScriptsRepository()
                for v in var_res.data:
                    raw_script = v.pop("generated_scripts", None)
                    if raw_script:
                        v["script"] = script_repo._to_schema(raw_script)
                    else:
                        v["script"] = None
                    variants.append(ComparisonVariantOut(**v))
            
            comp["variants"] = variants
            return ComparisonOut(**comp)
        except Exception as exc:
            raise RepositoryError(f"Database error: {exc}") from exc

    async def update_comparison(self, comparison_id: UUID, updates: dict) -> ComparisonOut:
        try:
            self.client.client.table("script_comparisons").update(updates).eq("id", str(comparison_id)).execute()
            return await self.get_comparison(comparison_id)
        except Exception as exc:
            raise RepositoryError(f"Database error: {exc}") from exc

    async def get_all_comparisons(self, user_id: UUID) -> list[ComparisonOut]:
        try:
            res = self.client.client.table("script_comparisons").select("*").eq("user_id", str(user_id)).execute()
            comps = res.data or []
            
            if not comps:
                return []
                
            comp_ids = [c["id"] for c in comps]
            var_res = self.client.client.table("comparison_variants").select("*").in_("comparison_id", comp_ids).execute()
            variants_data = var_res.data or []
            
            comps_map = {c["id"]: c for c in comps}
            for c in comps_map.values():
                c["variants"] = []
                
            for v in variants_data:
                comp_id = v["comparison_id"]
                if comp_id in comps_map:
                    comps_map[comp_id]["variants"].append(ComparisonVariantOut(**v))
            
            return [ComparisonOut(**c) for c in comps]
        except Exception as exc:
            raise RepositoryError(f"Database error: {exc}") from exc
