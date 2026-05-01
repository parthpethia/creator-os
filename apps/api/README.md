# API Service (apps/api)

FastAPI backend for CreatorOS MVP.

Includes API routes, service layer, workers, models, and repositories.

## Local development

### 1) Create and activate a virtualenv

From the repo root:

- Create: `python -m venv .venv`
- Activate (PowerShell): `./.venv/Scripts/Activate.ps1`

### 2) Install dependencies

Run:

- `python -m pip install -r apps/api/requirements.txt`

### 3) Configure Supabase env vars

The API repositories use Supabase. You must set the following variables:

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

Optional but recommended:

- `SUPABASE_JWT_SECRET`

For convenience, copy the template and fill it in:

- Copy `apps/api/.env.example` to `apps/api/.env`

The API loads `apps/api/.env` automatically in development (via `python-dotenv`).

### 4) Run the server

From `apps/api`:

- `python run.py`
