# CreatorOS — Phase 0 Repository Baseline

**Date:** September 7, 2026  
**Auditor:** Principal Full-Stack Engineer + Senior Backend Engineer + DevOps/SRE  
**Repository:** `D:\Projects\CREATOR-OS`  

---

## 1. System & Environment Baseline

| Metric | Value |
| :--- | :--- |
| **Operating System** | Windows 11 / Windows Server (PowerShell 7.5.x) |
| **Node.js Version** | `v22.19.0` |
| **Global npm Version** | `10.9.3` |
| **Configured Package Manager** | `pnpm@9.0.0` (in root `package.json`) |
| **Active pnpm Version** | `pnpm@9.15.9` (installed at `D:\npm-global\pnpm.cmd`) |
| **Next.js Version** | `16.2.0` |
| **React Version** | `19.2.0` |
| **Supabase SDKs** | `@supabase/ssr@0.10.2`, `@supabase/supabase-js@2.104.1` |
| **AI SDK** | `ai@6.0.172`, `@ai-sdk/openai@3.0.55` |
| **Tailwind CSS** | `@tailwindcss/postcss@4.2.4`, `tailwindcss@4.2.4` |

---

## 2. Git Repository Baseline

| Item | Value |
| :--- | :--- |
| **Current Branch** | `main` |
| **Current Commit** | `7fcdf70` (*baseline: pre-hardening audit snapshot*) |
| **Commit Author** | Parth Pethia `<parthpethia@gmail.com>` |
| **Commit Timestamp** | Wed Aug 26 11:05:09 2026 +0530 |
| **Remote Origin** | *None configured* (clean local repository) |
| **Working Tree Status** | Only untracked `docs/` containing forensic audit documentation |

---

## 3. Confirmed Baseline Defects Before Remediation

The findings documented in `PRODUCTION_FORENSIC_AUDIT.md` were re-verified against the repository:

1. **Compilation Blocker (`tsconfig.json`):**
   `apps/web/tsconfig.json` extends `@repo/typescript-config/nextjs.json`. It lacks `compilerOptions.baseUrl` and `compilerOptions.paths` (`"@/*": ["./*"]`). Running `next build` fails with 40+ module resolution errors (`Can't resolve '@/lib/...'`).
2. **Missing Package (`stripe`):**
   `apps/web/lib/stripe.ts` imports `stripe`, but `stripe` is not in `apps/web/package.json` or root `package.json`.
3. **Undefined Icon Component (`Target`):**
   `apps/web/app/dashboard/page.tsx:90` renders `<Target className="h-4 w-4" />`, but `Target` is not imported from `lucide-react`.
4. **Next.js 16 Async Primitives Runtime Failure:**
   `apps/web/lib/supabase/server.ts:5` calls `const cookieStore = cookies()`. In Next.js 16, `cookies()` returns a `Promise`. Calling `.get()` on a `Promise` throws `TypeError: cookieStore.get is not a function`, crashing every server API route.
   `apps/web/app/api/stripe/webhook/route.ts:14` calls `headers().get(...)` synchronously, which similarly throws `TypeError: headers().get is not a function`.
5. **Inert Authentication & Onboarding:**
   `apps/web/app/login/page.tsx` and `register/page.tsx` contain static HTML forms with no `onSubmit` or `onClick` handlers. Supabase Auth is never invoked.
   `apps/web/app/onboarding/page.tsx` executes client navigation (`router.push('/dashboard')`) without database persistence.
6. **Database Column Mismatch:**
   Migration `00001_script_studio.sql` creates table `scripts` with `user_id` as primary foreign key. `apps/web/app/api/scripts/route.ts` queries and inserts `.eq("tenant_id", ...)` and `tenant_id`, causing PostgreSQL error: `column "tenant_id" of relation "scripts" does not exist`.
7. **Synchronous Serverless Execution Timeouts:**
   `POST /api/ai/scripts` executes unstreamed `generateObject` for full multi-section scripts with GPT-4o (15–35s). Exceeds Vercel Hobby 10s timeout, causing connection drop and browser `TypeError: Failed to fetch`.
8. **Unsafe API Error & Response Contracts:**
   Server catches errors and returns plain text `new NextResponse("Internal Error", { status: 500 })`. Frontend client components execute `const data = await res.json()`, causing an unhandled `SyntaxError` on JSON parsing.
