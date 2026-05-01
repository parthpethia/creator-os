# CreatorOS Production Readiness Checklist

CreatorOS is deployment-ready as a lean startup beta when all items below are green.

## Hosting Recommendations

- Frontend (`apps/web`): **Vercel** (best fit for Next.js App Router and preview deploys).
- Backend (`apps/api`): **Railway** or **Render** (simple Python web service hosting with env management).
- Database/Auth: **Supabase** (already integrated for auth + persistence).

## Environment Setup

- **Frontend env**
  - Copy `apps/web/.env.example` to `apps/web/.env.local`.
  - Set:
    - `NEXT_PUBLIC_SUPABASE_URL`
    - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
    - `NEXT_PUBLIC_API_BASE_URL` (public URL of deployed API)
- **Backend env**
  - Copy `apps/api/.env.example` to service env vars.
  - Set:
    - `ENVIRONMENT=production`
    - `SUPABASE_URL`
    - `SUPABASE_SERVICE_ROLE_KEY`
    - `SUPABASE_JWT_SECRET`
    - `CORS_ALLOWED_ORIGINS` to your frontend domain(s), comma-separated.

## Build and Runtime Sanity

- **Frontend**
  - Run `npm install` in `apps/web`.
  - Run `npm run build` in `apps/web`.
  - Ensure no missing env var crash at build/runtime.
- **Backend**
  - Install from `apps/api/requirements.txt` (or `pyproject.toml`).
  - Start with `python run.py` (or platform Procfile).
  - Confirm:
    - `GET /healthz` returns `{"status":"ok"}`
    - `GET /api/v1/health` returns `{"status":"ok"}`

## Security and Access Controls

- Supabase JWT secret is set in backend (`SUPABASE_JWT_SECRET`).
- CORS wildcard is not used in production.
- Frontend protected routes redirect unauthenticated users to `/auth/login`.
- Backend routes requiring auth reject missing/invalid bearer tokens.

## Continuity Flow Validation

- Login and session restore work after full browser refresh.
- Creator DNA page restores from backend continuity endpoint when local cache is missing.
- Idea Lab restores latest generated ideas and best next move.
- Script Studio restores latest draft/script and allows explicit Save Draft.

## Railway / Render Notes

- Service root: `apps/api`
- Start command: `python run.py`
- Procfile is included (`apps/api/Procfile`).
- Port binding uses `PORT` env automatically.

## Launch Sequence

1. Deploy backend and verify `/healthz`.
2. Set frontend `NEXT_PUBLIC_API_BASE_URL` to backend public URL.
3. Deploy frontend.
4. Smoke test:
   - signup/login
   - upload scripts
   - analyze DNA
   - generate ideas
   - generate + save draft
   - refresh and verify continuity restore
5. Invite first beta creators.
