# 🚀 CREATOR OS — Phase 2: VC-Ready Productization

> **An AI operating system for content that learns how a creator creates, identifies what they should create next, helps them make it, and learns from what actually performs.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009485?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15+-000000?style=flat-square&logo=next.js)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-336791?style=flat-square&logo=postgresql)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

---

## 📖 The Closed-Loop Flywheel

Unlike generic one-way prompt generators, CreatorOS closes the loop on creative execution:

```text
UNDERSTAND (Creator DNA)
      ↓
DISCOVER (Opportunity Intelligence)
      ↓
CREATE (Script Studio A/B/C Variants)
      ↓
REVIEW (Actionable AI Retention Audit)
      ↓
PUBLISH & EXPORT (Teleprompter & Repurposing)
      ↓
MEASURE (Real Content Performance)
      ↓
LEARN (Compounding Strategic DNA)
      ↺
```

---

## 🎯 5-Minute VC Demo Mode

A self-contained, deterministic demonstration flow is available at `/dashboard/demo`.

* **Persona:** Alex Sharma (AI + Developer Productivity, YouTube)
* **Synthetic Baseline:** 25 historical scripts, 14 published videos, 184,500 views, 8 performance feedback signals
* **Runbook:** See [`docs/VC_DEMO_CHECKLIST.md`](docs/VC_DEMO_CHECKLIST.md) for the exact minute-by-minute pitch script.

### Seed & Reset Demo Workspace

```bash
# Seed Alex Sharma demo workspace (isolated with is_demo=True)
python apps/api/scripts/seed_demo.py

# Clean reset of demo data (preserves all real production accounts)
python apps/api/scripts/reset_demo.py
```

---

## 🛠️ Free-First AI Architecture (₹0 / $0 Spend)

CreatorOS is architected to run with zero mandatory cloud API costs:

1. **Local Ollama Inference (₹0 Spend)**:
   * Connects to `http://localhost:11434` with models like `llama3.2`, `qwen2.5`, or `mistral`.
   * Private, offline-capable, zero data leaves your local machine.
2. **Groq Free Cloud Tier**:
   * Hosted inference using `llama-3.3-70b-versatile` with free tier rate limits.
3. **Optional BYOK Providers**:
   * Add your own keys for OpenAI (GPT-4o), Anthropic (Claude 3.5 Sonnet), or Google Gemini in `apps/api/.env`.

---

## 🚀 Getting Started

### 1. Clone the Repository
```bash
git clone https://github.com/parthpethia/creator-os.git
cd creator-os
```

### 2. Backend Setup (`apps/api`)
```bash
cd apps/api

# Create & activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies in editable mode
pip install -e .

# Configure environment
cp .env.example .env

# Run FastAPI backend
python run.py
```

Backend will be live at `http://localhost:8000` (API documentation at `http://localhost:8000/docs`).

### 3. Frontend Setup (`apps/web`)
```bash
cd apps/web

# Install dependencies
npm install

# Run Next.js 15 dev server
npm run dev
```

Web application will be live at `http://localhost:3000`.

---

## 🧪 Testing & Verification

```bash
# Run backend test suite
pytest apps/api/tests/test_content_ingestion.py apps/api/tests/test_ideas_interactions.py apps/api/tests/test_scripts_ai_and_review.py apps/api/tests/test_phase3_creator_loop.py apps/api/tests/test_phase2_ai_intelligence.py

# Typecheck frontend
cd apps/web && npx tsc --noEmit

# Production frontend build
cd apps/web && npm run build
```

---

## 📁 Project Structure

```text
creator-os/
├── apps/
│   ├── api/                 # FastAPI Backend Service (Python 3.11+)
│   │   ├── app/
│   │   │   ├── api/v1/      # REST API endpoints (scripts, dna, ideas, health, repurpose)
│   │   │   ├── core/        # Security, config, token encryption
│   │   │   ├── repos/       # Supabase data repositories & RLS
│   │   │   └── services/    # AI provider router, scripts service, ingestion
│   │   ├── scripts/         # Demo seed & reset scripts (seed_demo.py, reset_demo.py)
│   │   └── tests/           # Pytest verification suites
│   └── web/                 # Next.js 15 App Router Frontend
│       ├── src/app/
│       │   ├── page.tsx     # Polished marketing landing page with UI previews
│       │   └── dashboard/   # Creator workspace (DNA, Idea Lab, Studio, Library, Performance, Demo, Health)
│       └── src/components/  # Modular design system (InsightCard, Teleprompter, RepurposeModal)
├── docs/
│   └── VC_DEMO_CHECKLIST.md # 5-minute VC demo runbook and pitch script
├── infra/
│   └── supabase/            # Migrations & database schemas
└── README.md
```

---

## 📝 License

This project is licensed under the MIT License – see the [LICENSE](LICENSE) file for details.
