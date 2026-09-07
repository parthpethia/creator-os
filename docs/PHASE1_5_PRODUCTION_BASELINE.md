# CreatorOS — Phase 1.5 Production Baseline & Deployment Forensic Audit

**Document Status:** Complete Forensic Baseline  
**Engineer / SRE:** Principal Software Engineer & Production SRE  
**Target Repository:** `D:\Projects\CREATOR-OS`  
**Evaluation Date:** September 7, 2026  

---

## Executive Summary

Phase 1.5 was initiated to answer one decisive question: **Does CreatorOS actually work after deployment on Vercel with real Supabase and AI infrastructure?**

A rigorous forensic audit of the live cloud infrastructure (Vercel, Supabase GoTrue, Supabase PostgreSQL, and Groq/OpenAI) revealed that **the deployed production system is fundamentally disconnected from the current codebase**. The live Vercel deployment is running an obsolete commit from an abandoned dual-server architecture (FastAPI Python backend + Next.js 15 frontend), while the modernized, stabilized Next.js 16 fullstack monorepo has never been deployed to Vercel or pushed to GitHub.

Furthermore, the production database has never had the Script Studio migrations applied, meaning core tables (`scripts`, `tenants`, `hooks`) do not exist in production Supabase.

---

## 1. Deployment Topology & Configuration

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      CURRENT LIVE PRODUCTION STATE                      │
├────────────────────────────────┬────────────────────────────────────────┤
│ Vercel Project                 │ parthpethias-projects/creator-os       │
│ Vercel Project ID              │ prj_EFzfg04AYHwGosodZsRS05DpxDNY       │
│ Active Production Deployment   │ dpl_8NxzupNYhJHdeFzXjmCqAwHCLkVx       │
│ Deployment Created             │ Mon Sep 07 2026 02:03:26 GMT+0530 (17h)│
│ Production Custom Domain       │ https://creatoros.pethiya.com          │
│ Production Domain Status       │ FAILED (DNS: "No such host is known")  │
│ Live Vercel Aliases            │ https://creator-os-gules.vercel.app    │
│                                │ https://creator-os-parthpethias-...    │
│ Deployed Git Commit            │ 74386130ddf1fd90460a15e9df1494b6cc5995 │
│ Deployed Architecture          │ OLD: Next.js 15 + Python FastAPI 8000  │
│ Deployed Vercel Root Directory │ apps/web                               │
│ Deployed Build Command         │ npm run build                          │
│ Deployed Install Command       │ npm install                            │
│ Live Supabase Project Ref      │ gcqgbsfzyeyubmjvgfss                   │
│ Live Supabase URL              │ https://gcqgbsfzyeyubmjvgfss.supabase.co
│ Live Supabase Auth Engine      │ GoTrue v2.196.0 (Live & Responding)    │
│ Live Supabase Database         │ PostgreSQL 16 (Script tables MISSING)  │
│ Active AI Provider in Cloud    │ Groq (`llama-3.3-70b` / `gpt-oss-20b`) │
└────────────────────────────────┴────────────────────────────────────────┘
```

---

## 2. Commit Alignment & Synchronization Audit

| Environment | Commit SHA | Branch | Architecture / Description | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Local Workspace** | `e552f23` (HEAD) | `main` | Fullstack Next.js 16 App Router Monorepo with Turborepo & pnpm | **STABLE LOCALLY** (check-types & build PASS) |
| **Git Remote (`origin`)** | `7438613` | `main` | Dual-system: Python FastAPI backend (`apps/api`) + Next.js 15 (`apps/web`) | **MISMATCHED ARCHITECTURE** |
| **Vercel Production** | `7438613` | `main` | Python-dependent frontend invoking `http://localhost:8000` | **FATAL FAILURE** ("Failed to fetch" on all actions) |

### Key Forensic Insight
The local repository in `D:\Projects\CREATOR-OS` had **NO Git remote configured** (`REMOTE NOT CONFIGURED`). Commit `e552f23` (containing Phase 0 and Phase 1 reliability hardening, Next.js 16 async migration, interactive auth forms, and health endpoints) exists exclusively on the local machine. Vercel is serving an old build from commit `7438613`.

---

## 3. Production Environment Variable Matrix

The actual environment variables deployed on Vercel project `creator-os` were pulled and forensically examined:

| Variable Name | Environment Scope | Current Cloud Value Status | Correct for Next.js 16 Monorepo? | Risk / Finding |
| :--- | :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_SUPABASE_URL` | Production | Present (`https://gcqg...supabase.co`) | Yes | Valid live Supabase instance |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Production | Present (JWT Anon Key, 208 chars) | Yes | Valid live anon key |
| `CREATOROS_SERVICE_ROLE_KEY` | Preview, Production | Present (JWT Service Role, 219 chars)| Partial | Mismatched variable name (`SUPABASE_SERVICE_ROLE_KEY` expected) |
| `AI_PROVIDER` | Preview, Production | `"groq"` | Partial | Cloud configured for Groq, not OpenAI |
| `GROQ_API_KEY` | Preview, Production | Present (Valid Groq Key, 56 chars) | Yes | Verified live; enables 2s LLM generation |
| `OPENAI_API_KEY` | None | **MISSING** | No | Code expecting OpenAI fails immediately |
| `NEXT_PUBLIC_APP_URL` | None | **MISSING** | No | Falls back to `VERCEL_URL` |
| `STRIPE_SECRET_KEY` | None | **MISSING** | No | Safe via lazy proxy fallback |
| `STRIPE_WEBHOOK_SECRET` | None | **MISSING** | No | Safe via lazy proxy fallback |
| `NEXT_PUBLIC_API_BASE_URL` | Preview, Production | `"http://localhost:8000"` | **NO (FATAL)** | **Causes browser "Failed to fetch" error** |
| `CORS_ALLOWED_ORIGINS` | Preview, Production | `"http://localhost:3000"` | **NO (DEV LEAK)** | Hardcoded localhost leaked to production |

---

## 4. Live Route Probing & Production Verification

Direct HTTP requests against the live Vercel production deployment (`https://creator-os-gules.vercel.app`):

```bash
/api/health      -> HTTP 404 Not Found
/login           -> HTTP 404 Not Found
/register        -> HTTP 404 Not Found
/dashboard       -> HTTP 307 Temporary Redirect (Location: /auth/login?redirect=%2Fdashboard)
/api/scripts     -> HTTP 404 Not Found
/api/ai/hooks    -> HTTP 404 Not Found
/api/ai/scripts  -> HTTP 404 Not Found
```

### Why every request returns HTTP 404
The deployed commit on Vercel does not contain any of the Next.js 16 App Router API routes (`/api/health`, `/api/scripts`, `/api/ai/*`). Instead, it is the old Next.js 15 application whose dashboard redirect routes to `/auth/login`, and whose frontend client attempts to fetch from `http://localhost:8000`.

---

## 5. Live Database Schema Baseline

Direct inspection of PostgREST schema cache on `gcqgbsfzyeyubmjvgfss.supabase.co`:

```text
Table users:                        EXISTS (HTTP 206, 7 columns: id, email, display_name, primary_platform, primary_niche, created_at, updated_at)
Table usage_logs:                   EXISTS (HTTP 200, 0 rows)
Table scripts:                      MISSING (PGRST205: Could not find table 'public.scripts')
Table tenants:                      MISSING (PGRST205: Could not find table 'public.tenants')
Table hooks:                        MISSING (PGRST205: Could not find table 'public.hooks')
Table subscriptions:                MISSING (PGRST205: Could not find table 'public.subscriptions')
Table brand_voices:                 MISSING
Table creator_voice_embeddings:     MISSING
```

**Finding:** The consolidated Script Studio migrations (`00000_initial_schema.sql`, `00001_script_studio.sql`, `00004_script_tenancy_alignment.sql`) have **never been executed** against the production Supabase database.
