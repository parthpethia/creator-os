-- 00011_trend_intelligence.sql
-- Sprint 7 — Phase 1: Live Trend Intelligence Foundation
--
-- Creates the trend ingestion data model:
--   • trend_signals       — individual trend signals from external sources
--   • trend_ingestion_runs — audit log for each ingestion pipeline execution
--
-- Architecture notes:
--   - trend_signals is NOT user-scoped — trends are global market data.
--   - RLS is enabled on trend_signals with a read-only policy for authenticated users
--     and full access for the service role (ingestion pipeline).
--   - trend_ingestion_runs is service-internal; no public read access.
--   - Deduplication is handled via a UNIQUE constraint on (source, url) to prevent
--     re-ingesting identical signals within the same run.


-- ─────────────────────────────────────────────────────────────────────────────
-- 1. trend_signals
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS public.trend_signals (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source          text NOT NULL CHECK (source IN ('reddit', 'google_trends', 'youtube', 'rss', 'twitter')),
    topic           text NOT NULL,
    description     text,
    url             text,
    trend_score     double precision NOT NULL DEFAULT 0.0,
    momentum_score  double precision NOT NULL DEFAULT 0.0,
    niche           text,
    fetched_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz,
    metadata        jsonb DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

-- Deduplication: prevent identical URL+source combos
CREATE UNIQUE INDEX IF NOT EXISTS idx_trend_signals_source_url
    ON public.trend_signals (source, url)
    WHERE url IS NOT NULL;

-- Query-path indexes
CREATE INDEX IF NOT EXISTS idx_trend_signals_topic
    ON public.trend_signals (topic);

CREATE INDEX IF NOT EXISTS idx_trend_signals_source
    ON public.trend_signals (source);

CREATE INDEX IF NOT EXISTS idx_trend_signals_fetched_at
    ON public.trend_signals (fetched_at DESC);

CREATE INDEX IF NOT EXISTS idx_trend_signals_trend_score
    ON public.trend_signals (trend_score DESC);

CREATE INDEX IF NOT EXISTS idx_trend_signals_niche
    ON public.trend_signals (niche)
    WHERE niche IS NOT NULL;

-- Auto-update updated_at on row modification
CREATE TRIGGER set_updated_at_trend_signals
    BEFORE UPDATE ON public.trend_signals
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();


-- ─────────────────────────────────────────────────────────────────────────────
-- 2. trend_ingestion_runs
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS public.trend_ingestion_runs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source              text NOT NULL,
    started_at          timestamptz NOT NULL DEFAULT now(),
    completed_at        timestamptz,
    success             boolean,
    error_message       text,
    signals_ingested    integer NOT NULL DEFAULT 0,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_trend_ingestion_runs_source
    ON public.trend_ingestion_runs (source);

CREATE INDEX IF NOT EXISTS idx_trend_ingestion_runs_started_at
    ON public.trend_ingestion_runs (started_at DESC);


-- ─────────────────────────────────────────────────────────────────────────────
-- 3. Row Level Security
-- ─────────────────────────────────────────────────────────────────────────────

ALTER TABLE public.trend_signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trend_ingestion_runs ENABLE ROW LEVEL SECURITY;

-- trend_signals: any authenticated user can READ (global market data)
CREATE POLICY "Authenticated users can read trend signals"
    ON public.trend_signals
    FOR SELECT
    TO authenticated
    USING (true);

-- trend_signals: only service role can INSERT/UPDATE/DELETE (ingestion pipeline)
CREATE POLICY "Service role manages trend signals"
    ON public.trend_signals
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- trend_ingestion_runs: service role only (internal audit)
CREATE POLICY "Service role manages ingestion runs"
    ON public.trend_ingestion_runs
    FOR ALL
    TO service_role
    USING (true)
    WITH CHECK (true);

-- Authenticated users can view ingestion health (read-only)
CREATE POLICY "Authenticated users can read ingestion runs"
    ON public.trend_ingestion_runs
    FOR SELECT
    TO authenticated
    USING (true);
