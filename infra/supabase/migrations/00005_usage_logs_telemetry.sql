-- 00005: Usage logs / telemetry table
-- Supports lightweight observability for the staging beta.
--
-- Design notes:
--   - Insert-only from backend via service role (bypasses RLS).
--   - No INSERT policy needed — service role is exempt from RLS by default.
--   - Users can SELECT their own logs only (for potential future self-service).
--   - Telemetry is expendable: loss of background-task writes is acceptable.

CREATE TABLE IF NOT EXISTS public.usage_logs (
    id            uuid        DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id       uuid        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    action        text        NOT NULL,
    resource_type text        NOT NULL DEFAULT 'telemetry',
    resource_id   uuid,
    metadata      jsonb,
    created_at    timestamptz DEFAULT now()
);

-- Index for querying by user + action type (dashboard observability)
CREATE INDEX IF NOT EXISTS idx_usage_logs_user_action
    ON public.usage_logs(user_id, action);

-- Index for time-range queries
CREATE INDEX IF NOT EXISTS idx_usage_logs_created_at
    ON public.usage_logs(created_at DESC);

-- RLS: service role inserts (bypasses RLS), users can only read their own.
ALTER TABLE public.usage_logs ENABLE ROW LEVEL SECURITY;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'usage_logs' AND policyname = 'usage_logs_select_own'
    ) THEN
        CREATE POLICY usage_logs_select_own
            ON public.usage_logs FOR SELECT
            USING (auth.uid() = user_id);
    END IF;
END $$;
