-- Reversal script (Antidote) for schema.sql, 00003_performance_loop.sql, 00004_sprint65_comparisons.sql, and 00005_usage_logs_telemetry.sql
-- WARNING: This will permanently delete all data in these tables.

-- Drop tables in reverse dependency order (CASCADE handles any straggling foreign keys, indexes, policies, and triggers)
DROP TABLE IF EXISTS public.usage_logs CASCADE;
DROP TABLE IF EXISTS public.comparison_variants CASCADE;
DROP TABLE IF EXISTS public.script_comparisons CASCADE;
DROP TABLE IF EXISTS public.script_performance_snapshots CASCADE;
DROP TABLE IF EXISTS public.generated_scripts CASCADE;
DROP TABLE IF EXISTS public.generated_ideas CASCADE;
DROP TABLE IF EXISTS public.uploaded_scripts CASCADE;
DROP TABLE IF EXISTS public.creator_profiles CASCADE;
DROP TABLE IF EXISTS public.users CASCADE;

-- Drop generic functions created in schema.sql
DROP FUNCTION IF EXISTS public.set_updated_at() CASCADE;

-- Extensions are often shared with other things, so these are commented out by default.
-- Uncomment if you also want to remove the extensions installed by schema.sql
-- DROP EXTENSION IF EXISTS pg_trgm CASCADE;
-- DROP EXTENSION IF EXISTS pgcrypto CASCADE;
