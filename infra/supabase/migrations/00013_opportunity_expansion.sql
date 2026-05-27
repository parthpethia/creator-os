-- 00013_opportunity_expansion.sql
-- Sprint 7 — Phase 3: Strategic Opportunity Expansion Engine
--
-- Creates:
--   • trend_opportunity_expansions — differentiated strategic angles per trend-creator match
--
-- Architecture notes:
--   - Each row is one strategic angle for a specific trend_creator_match + user.
--   - UNIQUE(trend_match_id, angle_title) prevents duplicate angle names per match.
--   - RLS ensures creators can only read their own expansions.
--   - Service role has full access (expansion pipeline runs server-side).
--   - Scoring columns are non-nullable with honest defaults of 0.0.
--   - expansion_type is constrained to the six canonical dimensions.


-- ─────────────────────────────────────────────────────────────────────────────
-- 1. trend_opportunity_expansions
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS public.trend_opportunity_expansions (
    id                      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    trend_match_id          uuid NOT NULL REFERENCES public.trend_creator_matches(id) ON DELETE CASCADE,
    user_id                 uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,

    -- Expansion dimension
    expansion_type          text NOT NULL DEFAULT ''
        CHECK (expansion_type IN (
            'contrarian',
            'authority',
            'storytelling',
            'tactical_breakdown',
            'audience_pain_point',
            'future_prediction'
        )),

    -- Strategic content
    angle_title             text NOT NULL DEFAULT '',
    hook_angle              text NOT NULL DEFAULT '',
    strategic_positioning   text NOT NULL DEFAULT '',
    differentiation_reason  text NOT NULL DEFAULT '',
    recommended_cta         text NOT NULL DEFAULT '',
    content_structure       jsonb DEFAULT '{}'::jsonb,

    -- Scoring dimensions (all 0–100 range, never fabricated)
    novelty_score           double precision NOT NULL DEFAULT 0.0,
    saturation_risk         double precision NOT NULL DEFAULT 0.0,
    alignment_score         double precision NOT NULL DEFAULT 0.0,

    created_at              timestamptz NOT NULL DEFAULT now()
);


-- ─────────────────────────────────────────────────────────────────────────────
-- 2. Deduplication constraint
-- ─────────────────────────────────────────────────────────────────────────────

CREATE UNIQUE INDEX IF NOT EXISTS idx_opportunity_expansions_dedup
    ON public.trend_opportunity_expansions (trend_match_id, angle_title);


-- ─────────────────────────────────────────────────────────────────────────────
-- 3. Query-path indexes
-- ─────────────────────────────────────────────────────────────────────────────

CREATE INDEX IF NOT EXISTS idx_opportunity_expansions_user_id
    ON public.trend_opportunity_expansions (user_id);

CREATE INDEX IF NOT EXISTS idx_opportunity_expansions_trend_match_id
    ON public.trend_opportunity_expansions (trend_match_id);

CREATE INDEX IF NOT EXISTS idx_opportunity_expansions_novelty
    ON public.trend_opportunity_expansions (novelty_score DESC);


-- ─────────────────────────────────────────────────────────────────────────────
-- 4. Row Level Security
-- ─────────────────────────────────────────────────────────────────────────────

ALTER TABLE public.trend_opportunity_expansions ENABLE ROW LEVEL SECURITY;

-- Creators can only read their own expansions (initplan-cached auth.uid())
CREATE POLICY "Users can read own opportunity expansions"
    ON public.trend_opportunity_expansions
    FOR SELECT
    TO authenticated
    USING (user_id = (SELECT auth.uid()));

-- Service role has full access (expansion pipeline)
CREATE POLICY "Service role manages opportunity expansions"
    ON public.trend_opportunity_expansions
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
