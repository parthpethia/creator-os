# CreatorOS MVP Supabase Data Architecture

## Scope

Lean schema for CreatorOS MVP product flow:
1. Signup/Login
2. Upload scripts
3. Analyze Creator DNA
4. Generate ideas
5. Generate scripts

Primary SQL file: `infra/supabase/schema.sql`

## Table Definitions (MVP)

- `users`
  - App profile table keyed to `auth.users.id`
  - Stores display and onboarding context (`primary_platform`, `primary_niche`)
  - One row per authenticated user

- `creator_profiles`
  - One-to-one strategic identity summary per user
  - Stores tone and style interpretation (`tone_summary`, `hook_style`, `pacing_style`, `cta_behavior`)
  - Includes `dna_confidence_score` and `profile_version`

- `uploaded_scripts`
  - Script corpus source for DNA analysis
  - Supports both file and paste flows (`source_type`)
  - Keeps storage metadata and normalized text (`storage_path`, `raw_text`)
  - Includes processing status for async readiness

- `generated_ideas`
  - Idea Lab outputs tied to user profile
  - Stores topic, hook, fit rationale, format/category/goal and strategic score
  - `is_saved` supports lightweight bookmarking

- `generated_scripts`
  - Script Studio draft outputs
  - Optional relation to selected idea (`idea_id`)
  - Stores canonical pieces (`hook`, `body`, `cta`) plus flexible `structure_json`
  - Includes match/quality score placeholders

## Relationships

- `auth.users (Supabase managed)` 1--1 `public.users`
- `public.users` 1--1 `creator_profiles`
- `public.users` 1--many `uploaded_scripts`
- `public.users` 1--many `generated_ideas`
- `public.users` 1--many `generated_scripts`
- `generated_ideas` 1--many `generated_scripts` (optional per script)

This keeps the data model simple while preserving clear ownership and traceability.

## Supabase Auth Integration (Recommended)

- Use Supabase Auth as source of identity (`auth.users`)
- On first login/signup:
  1. Verify session JWT in backend
  2. Upsert into `public.users` using `auth.uid()` as `id`
  3. Create default `creator_profiles` row lazily when first analysis runs

- Frontend:
  - Use Supabase client session for protected dashboard routes
  - Pass bearer token to FastAPI for server-side authorization

- Backend:
  - Validate JWT (Supabase JWK)
  - Resolve current user via `auth.uid()`/subject and query `public.users`

## Security / RLS

- RLS enabled on all five MVP tables
- Owner-only policies using `auth.uid() = user_id` (or `id` on `users`)
- This is enough for MVP isolation and avoids heavy role complexity

## Why This Is Startup-Lean

- Only 5 product tables for the full creator flow
- No premature normalization into many analytics tables
- Flexible fields (`structure_json`) where schema certainty is low
- Indexed on high-frequency dashboard queries (`user_id + created_at`)
- Ready for incremental evolution (embeddings, feedback loops, usage/billing) without rewrites
