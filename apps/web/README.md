# Web App (pps/web)

Next.js + Tailwind frontend shell.

Purpose:
- Hosts landing, auth, and core creator workflows
- Consumes backend APIs
- Keeps UI/domain logic separated under src
"@

Set-Content -Path 'apps/web/src/README.md' -Value @"
# Web Source (pps/web/src)

Frontend source code.

- pp: Next.js App Router entrypoints
- components: reusable UI building blocks
- lib: client-side utilities, API clients, and types
