# CreatorOS — Production Environment Contract

**Document Version:** 1.0.0  
**Last Updated:** September 7, 2026  
**Auditor / Engineer:** Principal Full-Stack Engineer + Senior Backend Engineer + DevOps/SRE  
**Target Applications:** `apps/web` (Next.js 16 on Vercel)  

---

## 1. Environment Variable Specifications

The following table defines the complete, authoritative environment contract required for CreatorOS in production. Real secret values must never be checked into Git.

| Variable Name | Purpose | Required In Prod? | Used By | Where Configured | Example Format | Scope |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase project API gateway endpoint | **YES** | Browser client, Server client, Middleware | Vercel Environment Variables (`Production`, `Preview`, `Development`) | `https://[ref].supabase.co` | **Public** (Client + Server) |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase public anonymous API key (JWT) | **YES** | Browser client, Server client, Middleware | Vercel Environment Variables (`Production`, `Preview`, `Development`) | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...` | **Public** (Client + Server) |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase elevated admin key for background / webhook operations bypassing RLS | Conditional (Stripe Webhook) | [app/api/stripe/webhook/route.ts](file:///D:/Projects/CREATOR-OS/apps/web/app/api/stripe/webhook/route.ts) | Vercel Environment Variables (`Production` only) | `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...` | **Secret** (Server-only) |
| `OPENAI_API_KEY` | API key for OpenAI GPT-4o models | **YES** (for AI generation) | `@ai-sdk/openai` via [lib/ai/provider.ts](file:///D:/Projects/CREATOR-OS/apps/web/lib/ai/provider.ts) | Vercel Environment Variables (`Production`, `Preview`, `Development`) | `sk-proj-...` | **Secret** (Server-only) |
| `NEXT_PUBLIC_APP_URL` | Canonical public application URL for redirects | Recommended | Stripe Checkout, Stripe Billing Portal, Email Auth Callbacks | Vercel Environment Variables (`Production`, `Preview`) | `https://creatoros.vercel.app` | **Public** (Client + Server) |
| `STRIPE_SECRET_KEY` | Stripe Secret API key for checkout and billing portal | Conditional (Billing) | [lib/stripe.ts](file:///D:/Projects/CREATOR-OS/apps/web/lib/stripe.ts) | Vercel Environment Variables (`Production`) | `sk_live_...` or `sk_test_...` | **Secret** (Server-only) |
| `STRIPE_WEBHOOK_SECRET` | HMAC signature secret for verifying inbound Stripe webhooks | Conditional (Billing) | [app/api/stripe/webhook/route.ts](file:///D:/Projects/CREATOR-OS/apps/web/app/api/stripe/webhook/route.ts) | Vercel Environment Variables (`Production`) | `whsec_...` | **Secret** (Server-only) |

---

## 2. Runtime Environment Validation

Runtime validation is performed via [apps/web/lib/env.ts](file:///D:/Projects/CREATOR-OS/apps/web/lib/env.ts) and surfaced via the [/api/health](file:///D:/Projects/CREATOR-OS/apps/web/app/api/health/route.ts) endpoint.

```typescript
import { validateEnv } from "@/lib/env";

const envCheck = validateEnv();
// envCheck.valid: boolean
// envCheck.issues: string[] (descriptive missing variable names without leaking secrets)
// envCheck.hasOpenAI: boolean
// envCheck.hasStripe: boolean
```

### Health Check Endpoint Contract (`GET /api/health`)

When environment variables are properly configured:
```json
{
  "status": "ok",
  "timestamp": "2026-09-07T18:20:10.123Z",
  "checks": {
    "app": "ok",
    "env": "ok",
    "database": "ok",
    "aiConfigured": "yes"
  }
}
```

When required variables are missing:
```json
{
  "error": {
    "code": "ENV_MISCONFIGURED",
    "message": "Environment configuration incomplete: Missing NEXT_PUBLIC_SUPABASE_URL, Missing NEXT_PUBLIC_SUPABASE_ANON_KEY",
    "requestId": "5a65df92-6ff8-4177-84bc-2630248ad95c",
    "details": {
      "checks": {
        "app": "ok",
        "env": "missing_vars",
        "database": "unknown",
        "aiConfigured": "no"
      }
    }
  }
}
```

---

## 3. Removal of Dangerous Localhost Fallbacks

In the previous codebase, [apps/web/app/api/stripe/checkout/route.ts](file:///D:/Projects/CREATOR-OS/apps/web/app/api/stripe/checkout/route.ts) and `portal/route.ts` hardcoded:
```typescript
// PREVIOUS FLAW:
const domainUrl = process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3000";
```
In production, if `NEXT_PUBLIC_APP_URL` was omitted on Vercel, users completing Stripe checkout were redirected to their local machine (`http://localhost:3000`), breaking user sessions.

### Current Implementation:
```typescript
import { getAppUrl } from "@/lib/env";

// Evaluates NEXT_PUBLIC_APP_URL, falls back to VERCEL_URL (auto-injected by Vercel),
// or resolves to the request origin (new URL(req.url).origin).
const domainUrl = getAppUrl() || new URL(req.url).origin;
```
This guarantees that redirects always point back to the actual deployed environment.
