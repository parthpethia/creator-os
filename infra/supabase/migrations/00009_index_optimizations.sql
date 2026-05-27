-- 00009_index_optimizations.sql
-- Resolves linter warnings: adds missing foreign key indexes and drops unused indexes.

-- 1) Add missing foreign key indexes to prevent suboptimal query performance
CREATE INDEX IF NOT EXISTS idx_comparison_variants_generated_script_id
    ON public.comparison_variants(generated_script_id);

CREATE INDEX IF NOT EXISTS idx_script_comparisons_recommended_variant_id
    ON public.script_comparisons(recommended_variant_id);

-- While not explicitly flagged, indexing the other FK is standard practice
CREATE INDEX IF NOT EXISTS idx_script_comparisons_selected_variant_id
    ON public.script_comparisons(selected_variant_id);


