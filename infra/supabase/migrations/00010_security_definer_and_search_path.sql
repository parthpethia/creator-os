-- 00010_security_definer_and_search_path.sql
-- Resolves security linter warnings related to extension schemas, mutable search paths, and SECURITY DEFINER risks.

-- 1. Move pg_trgm extension to extensions schema
CREATE SCHEMA IF NOT EXISTS extensions;
ALTER EXTENSION pg_trgm SET SCHEMA extensions;

-- 2. Fix mutable search_path for set_updated_at to prevent malicious function hijacking
ALTER FUNCTION public.set_updated_at() SET search_path = '';

-- 3. Switch legacy SECURITY DEFINER functions to SECURITY INVOKER to prevent unauthorized privilege escalation
DO $$
DECLARE
    func_sig text;
BEGIN
    -- Dynamically find and alter the functions regardless of their exact argument signatures
    FOR func_sig IN
        SELECT p.oid::regprocedure::text
        FROM pg_proc p
        JOIN pg_namespace n ON p.pronamespace = n.oid
        WHERE n.nspname = 'public' AND p.proname IN ('match_voice_chunks', 'rls_auto_enable')
    LOOP
        EXECUTE 'ALTER FUNCTION ' || func_sig || ' SECURITY INVOKER;';
    END LOOP;
END $$;
