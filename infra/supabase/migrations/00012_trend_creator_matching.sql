-- 00012_trend_creator_matching.sql
-- Sprint 7 — Phase 2: Trend-to-Creator Intelligence Matching
--
-- Creates:
--   • trend_creator_matches — personalized trend-to-creator opportunity rankings
--
-- Architecture notes:
--   - Each row maps a global trend_signal to a specific creator (user_id).
--   - UNIQUE(user_id, trend_signal_id) prevents duplicate match rows.
--   - RLS ensures creators can only read their own matches.
--   - Service role has full access (matching pipeline runs server-side).
--   - Scoring columns are non-nullable with honest defaults of 0.0.


-- ─────────────────────────────────────────────────────────────────────────────
-- 1. trend_creator_matches
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS public.trend_creator_matches (
    id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                     uuid NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    trend_signal_id             uuid NOT NULL REFERENCES public.trend_signals(id) ON DELETE CASCADE,
    creator_profile_id          uuid REFERENCES public.creator_profiles(id) ON DELETE SET NULL,

    -- Scoring dimensions (all 0–100 range, never fabricated)
    relevance_score             double precision NOT NULL DEFAULT 0.0,
    opportunity_score           double precision NOT NULL DEFAULT 0.0,
    saturation_score            double precision NOT NULL DEFAULT 0.0,
    dna_alignment_score         double precision NOT NULL DEFAULT 0.0,
    audience_alignment_score    double precision NOT NULL DEFAULT 0.0,

    -- Explainability
    strategic_reason            text NOT NULL DEFAULT '',
    recommended_content_format  text NOT NULL DEFAULT '',

    -- Confidence & metadata
    confidence_level            text NOT NULL DEFAULT 'low'
        CHECK (confidence_level IN ('low', 'medium', 'high')),
    match_metadata              jsonb DEFAULT '{}'::jsonb,

    created_at                  timestamptz NOT NULL DEFAULT now(),
    updated_at                  timestamptz NOT NULL DEFAULT now()
);


-- ─────────────────────────────────────────────────────────────────────────────
-- 2. Deduplication constraint
-- ─────────────────────────────────────────────────────────────────────────────

CREATE UNIQUE INDEX IF NOT EXISTS idx_trend_creator_matches_dedup
    ON public.trend_creator_matches (user_id, trend_signal_id);


-- ─────────────────────────────────────────────────────────────────────────────
-- 3. Query-path indexes
-- ─────────────────────────────────────────────────────────────────────────────

CREATE INDEX IF NOT EXISTS idx_trend_creator_matches_user_id
    ON public.trend_creator_matches (user_id);

CREATE INDEX IF NOT EXISTS idx_trend_creator_matches_trend_signal_id
    ON public.trend_creator_matches (trend_signal_id);

CREATE INDEX IF NOT EXISTS idx_trend_creator_matches_relevance
    ON public.trend_creator_matches (relevance_score DESC);

CREATE INDEX IF NOT EXISTS idx_trend_creator_matches_opportunity
    ON public.trend_creator_matches (opportunity_score DESC);

CREATE INDEX IF NOT EXISTS idx_trend_creator_matches_user_opportunity
    ON public.trend_creator_matches (user_id, opportunity_score DESC);


-- ─────────────────────────────────────────────────────────────────────────────
-- 4. Auto-update updated_at
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TRIGGER set_updated_at_trend_creator_matches
    BEFORE UPDATE ON public.trend_creator_matches
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();


-- ─────────────────────────────────────────────────────────────────────────────
-- 5. Row Level Security
-- ─────────────────────────────────────────────────────────────────────────────

ALTER TABLE public.trend_creator_matches ENABLE ROW LEVEL SECURITY;

-- Creators can only read their own matches (initplan-cached auth.uid())
CREATE POLICY "Users can read own trend matches"
    ON public.trend_creator_matches
    FOR SELECT
    TO authenticated
    USING (user_id = (SELECT auth.uid()));

-- Service role has full access (matching pipeline)
CREATE POLICY "Service role manages trend matches"
    ON public.trend_creator_matches
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);
