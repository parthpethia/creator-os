# CreatorOS — Phase 1.5-B Failure Analysis & Incident Remediation

**Audit Period:** Phase 1.5-B Deployment & Verification  
**Auditor:** Principal Reliability Engineer & SRE  
**Document Classification:** Forensic Post-Mortem & Incident Log  

---

## 1. Incident 1: "TypeError: Failed to fetch" on Public Vercel

### Symptom
Any creator attempting to generate hooks, scripts, or view the library on the deployed Vercel application experienced an immediate browser-level crash:
`TypeError: Failed to fetch`

### Forensic Root Cause
1. The Vercel project was still running an obsolete build (commit `7438613`) from the abandoned dual-server architecture.
2. The Vercel production environment contained an active environment variable:
   ```text
   NEXT_PUBLIC_API_BASE_URL="http://localhost:8000"
   ```
3. In browser execution on a client device, `http://localhost:8000` attempts to connect to port 8000 on the visitor's local machine, which has no listening service, triggering `TypeError: Failed to fetch`.

### Resolution & Prevention
- Permanently deleted `NEXT_PUBLIC_API_BASE_URL` and `CORS_ALLOWED_ORIGINS` from Vercel production environment via Vercel CLI.
- Migrated all API calls to relative same-origin routes (`/api/*`).
- Deployed unified Next.js 16 fullstack monorepo commit `d6253d7`.
- Verified live HTTP 200 responses on all routes.

---

## 2. Incident 2: PostgREST 404 on `scripts`, `tenants`, `hooks`

### Symptom
Calling `/api/scripts` or querying tables via PostgREST returned:
```json
{"code":"PGRST205","details":null,"hint":null,"message":"Could not find the table 'public.scripts' in the schema cache"}
```

### Forensic Root Cause
The production Supabase database had only been initialized with an older Python schema (`uploaded_scripts`, `generated_scripts`, `users`). The consolidated Script Studio migrations (`00000_initial_schema.sql`, `00001_script_studio.sql`, `00004_script_tenancy_alignment.sql`) had never been executed on production Supabase.

### Resolution & Prevention
- Audited all schemas and synthesized an idempotent rollout script (`packages/db/migrations/00005_consolidated_production_rollout.sql`).
- Executed migration in Supabase SQL Editor.
- Issued `NOTIFY pgrst, 'reload schema';` to reload PostgREST cache.
- Verified all tables return HTTP 200.

---

## 3. Incident 3: AI Script Generation 500 Error (`jsonschema: additionalProperties`)

### Symptom
Calling `POST /api/ai/scripts` returned HTTP 500:
```json
{"error":{"code":"INTERNAL_ERROR","message":"Unable to generate your script right now. Please try again."}}
```

### Forensic Root Cause
From Vercel production runtime logs (`becea5d3-a259-48a3-b472-4bfef250f1c3`):
```text
AI_RetryError: Failed after 3 attempts. Last error: Generated JSON does not match the expected schema.
Error: jsonschema: '' does not validate with /additionalProperties:
additionalProperties 'type', 'additionalProperties', 'required', '$schema', 'properties' not allowed
```
The model `openai/gpt-oss-20b` occasionally hallucinated JSON Schema meta-definitions (returning `$schema`, `properties`, and `required` definitions rather than the data object itself) when receiving complex nested schemas with a system prompt that did not forbid schema meta-properties.

### Resolution & Prevention
1. Updated `script-agent.ts` system prompt with explicit prompt hygiene:
   `IMPORTANT: Return ONLY the script data object. Do not include json-schema definitions, properties, required, or meta fields.`
2. Ensured `apps/web/lib/ai/provider.ts` prioritizes `AI_PROVIDER === "groq"`.
3. Verified subsequent invocations return HTTP 200 OK in 3315ms with zero schema validation errors.

---

## 4. Incident 4: Custom Domain `creatoros.pethiya.com` DNS Resolution Failure

### Symptom
Accessing `https://creatoros.pethiya.com` results in `DNS_PROBE_FINISHED_NXDOMAIN`.

### Forensic Root Cause
PowerShell `Resolve-DnsName -Name creatoros.pethiya.com` fails. While the apex domain `pethiya.com` is active, no `CNAME` record has been configured for the `creatoros` subdomain in the DNS zone manager.

### Resolution & Prevention
The application is fully operational on `https://creator-os-gules.vercel.app`. To activate the custom domain, the domain owner must add:
```text
Type: CNAME
Name: creatoros
Target: cname.vercel-dns.com
TTL: 60 (or automatic)
```
Once added, Vercel will automatically provision SSL certificates.
