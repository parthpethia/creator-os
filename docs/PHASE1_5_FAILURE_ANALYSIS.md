# CreatorOS — Phase 1.5 Failure Analysis & Forensic Investigation

**Document Status:** Complete Forensic Root-Cause Analysis  
**Auditor:** Principal Software Engineer & Production SRE  
**Scope:** Elimination of "Failed to fetch", Deployment Blockers, and Data Inconsistencies  

---

## 1. Dissection of "Failed to fetch" in Production

### The Observed Symptom
Users visiting the deployed production application (`https://creator-os-gules.vercel.app` or `https://creatoros.pethiya.com`) reported that attempting any operation (login, hook generation, script studio) resulted in immediate browser network errors:
```text
TypeError: Failed to fetch
```
accompanied by console messages indicating network failures and backend unavailability.

### Forensic Investigation & Proof

```
Browser Client (https://creator-os-gules.vercel.app)
       │
       ▼  Reads process.env.NEXT_PUBLIC_API_BASE_URL
       │  Value: "http://localhost:8000"
       │
       ▼  Executes: fetch("http://localhost:8000/api/v1/scripts")
       │
       ▼  Attempts loopback TCP connection on client's machine (127.0.0.1:8000)
       │
       ▼  Connection Refused (ECONNREFUSED / ERR_CONNECTION_REFUSED)
       │
       ▼
Browser Throws: "TypeError: Failed to fetch"
```

### Incontrovertible Evidence
1. Inspection of Vercel production environment variables for project `creator-os` (`prj_EFzfg04AYHwGosodZsRS05DpxDNY`) revealed:
   ```text
   NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"
   CORS_ALLOWED_ORIGINS="http://localhost:3000"
   ```
2. The deployed commit `7438613` expected a local Python FastAPI service running on port 8000. In production, no backend was running on the end-user's device.
3. The browser security model strictly prevents accessing arbitrary loopback endpoints, triggering `Failed to fetch`.

### Why it Was NOT a CORS Bug
Engineers frequently mislabel this as "CORS". In reality, the HTTP request never reached any server to receive CORS headers; the TCP handshake was rejected at the operating system network stack of the client.

---

## 2. Dissection of HTTP 404 on API & Auth Routes

### The Observed Symptom
Direct network requests against the Vercel production domain:
* `GET /api/health` -> HTTP 404
* `GET /login` -> HTTP 404
* `GET /register` -> HTTP 404
* `GET /api/scripts` -> HTTP 404
* `GET /api/ai/hooks` -> HTTP 404
* `GET /api/ai/scripts` -> HTTP 404

### Root Cause
The active Vercel deployment (`dpl_8NxzupNYhJHdeFzXjmCqAwHCLkVx`) was deployed from Git commit `74386130ddf1fd90460a15e9df1494b6cc5995db` on branch `main` 17 hours ago.

At that commit, the Next.js App Router only possessed `/auth/login`, `/auth/forgot-password`, and legacy client routes. None of the Phase 0/1 routes (`/api/health`, `/api/scripts`, `/api/ai/*`, `/login`, `/register`) existed in that deployment. Every incoming request was routed by Next.js to the fallback 404 page.

---

## 3. Dissection of Database Persistence Failure

### The Observed Symptom
When sending an authenticated request to `POST /api/scripts`:
* **HTTP Status:** 500 Internal Server Error
* **Request ID:** `406f46a2-a3d8-4ede-a1b7-455a6052422d`
* **Response Body:**
  ```json
  {
    "error": {
      "code": "INTERNAL_ERROR",
      "message": "Failed to save script to database",
      "requestId": "406f46a2-a3d8-4ede-a1b7-455a6052422d"
    }
  }
  ```
* **Server-Side Structured Log:**
  ```json
  {
    "timestamp": "2026-09-07T13:24:41.111Z",
    "level": "error",
    "message": "Failed to insert script",
    "requestId": "406f46a2-a3d8-4ede-a1b7-455a6052422d",
    "userId": "c9bd4d81-5fd4-474a-a0a0-509a3462cefc",
    "route": "/api/scripts",
    "method": "POST",
    "error": "Could not find the table 'public.scripts' in the schema cache"
  }
  ```

### Root Cause
PostgREST error code `PGRST205`: `Could not find the table 'public.scripts' in the schema cache`.

The migrations defined in `packages/db/migrations/`:
* `00000_initial_schema.sql` (defines `tenants`, `users`, `subscriptions`)
* `00001_script_studio.sql` (defines `scripts`, `hooks`, `usage_logs`)
* `00004_script_tenancy_alignment.sql` (adds `tenant_id`, aligns RLS to `user_id = auth.uid()`)

were **never applied** to the production PostgreSQL database (`gcqgbsfzyeyubmjvgfss.supabase.co`). The database only contains legacy tables created during early prototyping (`uploaded_scripts`, `generated_scripts`, `creator_profiles`).

---

## 4. Dissection of GoTrue "Email Not Confirmed" Behavior

### The Observed Symptom
Users registering via `/register` who immediately attempt to log in receive:
```text
400 Bad Request: {"code":400,"error_code":"email_not_confirmed","msg":"Email not confirmed"}
```

### Root Cause
In Supabase Project Settings (`gcqgbsfzyeyubmjvgfss`), the GoTrue authentication service has **Confirm Email enabled**. When `supabase.auth.signUp()` executes, Supabase creates the user with `email_confirmed_at = null` and dispatches a verification email.

Until the creator clicks the link in their inbox, `supabase.auth.signInWithPassword()` rejects the credentials.

### UI Hardening Fix
The registration page (`apps/web/app/register/page.tsx`) was already hardened in Phase 1 to detect when `data.user && !data.session` is returned, displaying a dedicated "Confirm Your Email" banner informing the creator to check their inbox.

---

## 5. Dissection of Custom Domain Failure

### The Observed Symptom
Navigating to `https://creatoros.pethiya.com` results in:
```text
DNS Error: No such host is known
```

### Root Cause
The custom domain `creatoros.pethiya.com` is configured in Vercel project aliases, but the DNS authoritative nameserver for `pethiya.com` lacks a CNAME or A record pointing `creatoros` to `cname.vercel-dns.com` (76.76.21.21).

---

## 6. Dissection of Vercel Build Configuration Mismatch

### The Observed Configuration in Vercel
* **Root Directory:** `apps/web`
* **Install Command:** `npm install`
* **Build Command:** `npm run build`

### Why This Will Break if Redeployed from Git Without Changes
`CREATOR-OS` is a **Turborepo + pnpm monorepo**. In `apps/web/package.json`:
```json
"@repo/ui": "workspace:*",
"@repo/eslint-config": "workspace:*",
"@repo/typescript-config": "workspace:*"
```
If Vercel attempts `npm install` inside `apps/web`, `npm` cannot resolve `workspace:*` dependencies outside its directory.

### Remediation Required for Vercel
1. Set Root Directory to repository root (`.`) OR configure Vercel Monorepo Manager.
2. Ensure Vercel uses `pnpm install` (`pnpm@9`).
3. Set build command to `pnpm run build` or let Vercel auto-detect Turborepo.
