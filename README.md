# 🚀 CREATOR OS

> **AI-native operating system for creators, trends, and automated content execution.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009485?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15+-000000?style=flat-square&logo=next.js)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-336791?style=flat-square&logo=postgresql)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

---

## 📖 Table of Contents

- [Overview](#overview)
- [Vision](#-vision)
- [Key Features](#-key-features)
- [Tech Stack](#-tech-stack)
- [Getting Started](#-getting-started)
- [Project Structure](#-project-structure)
- [Database & Migrations](#-database--migrations)
- [Docker Setup](#-docker-setup)
- [Contributing](#-contributing)

---

## Overview

**CREATOR OS** is an agentic AI platform that autonomously discovers trends, matches them with creator profiles, generates high-performing content ideas, and automates execution workflows.

### Core Capabilities

- 🔍 **Trend Intelligence** – Detect emerging opportunities across platforms
- 👥 **Creator Matching** – Fit analysis between trends and creator voice profiles
- ✨ **Content Generation** – AI-powered scripts, hooks, and multi-platform assets
- 🤖 **Agent Orchestration** – Autonomous workflows backed by Supabase persistence and Celery task dispatch
- 📊 **Analytics & Ingestion** – Real-time YouTube / TikTok metric ingestion mapping to performance feedback loops

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend API** | Python 3.11+, FastAPI, Pydantic v2 |
| **Frontend Web** | Next.js 15, TypeScript, React 18, TailwindCSS |
| **Database** | PostgreSQL 16+ with `pgvector`, Supabase |
| **Caching & Ingestion** | Redis 7+ |
| **Async Tasks** | Celery |
| **AI/LLM** | OpenAI API, Anthropic Claude |
| **Containerization** | Docker, Docker Compose |
| **Testing** | pytest, TypeScript `tsc` |

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.11+**
- **Node.js 20+**
- **PostgreSQL 16+** (or Docker)
- **Redis 7+** (or Docker)

### Installation & Setup

#### 1. Clone the Repository
```bash
git clone https://github.com/parthpethia/creator-os.git
cd creator-os
```

#### 2. Backend Setup (`apps/api`)
```bash
cd apps/api

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install backend package in editable mode
pip install -e .

# Environment configuration
cp .env.example .env

# Run FastAPI dev server
python run.py
```

#### 3. Frontend Setup (`apps/web`)
```bash
cd apps/web

# Install dependencies
npm install

# Environment configuration
cp .env.example .env

# Run Next.js dev server
npm run dev
```

---

## 🐳 Docker Setup

Launch the entire stack (PostgreSQL with `pgvector`, Redis, FastAPI Backend, Next.js Frontend) in containers:

```bash
# Start all services in background
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

Services will be available at:
- **Web Interface**: `http://localhost:3000`
- **API Docs**: `http://localhost:8000/docs`
- **PostgreSQL**: `localhost:5432`
- **Redis**: `localhost:6379`

---

## 🗄️ Database & Migrations

Database schema bootstrapping and migrations are managed directly via SQL scripts under `infra/supabase/`:

- **Canonical Bootstrap Schema**: [`infra/supabase/schema.sql`](file:///d:/creator-os/infra/supabase/schema.sql)
- **Numbered Migrations**: [`infra/supabase/migrations/`](file:///d:/creator-os/infra/supabase/migrations/) (`00003_*.sql` through `00019_*.sql`)

### Verify Migration Consistency

To verify that `schema.sql` and all numbered migrations apply sequentially without conflicts:

```bash
python infra/verification/verify_migrations.py
```

---

## 📁 Project Structure

```
creator-os/
├── apps/
│   ├── api/                 # FastAPI Backend Service (Python 3.11+)
│   │   ├── app/
│   │   │   ├── agents/      # Autonomous AI agents & Celery tasks
│   │   │   ├── api/         # REST API endpoints & routers
│   │   │   ├── core/        # Config, security & token encryption
│   │   │   ├── repos/       # Supabase data repositories
│   │   │   ├── schemas/     # Pydantic data models
│   │   │   └── services/    # Business logic & provider routing
│   │   ├── tests/           # Backend pytest suite
│   │   ├── Dockerfile
│   │   └── pyproject.toml
│   └── web/                 # Next.js 15 Frontend (TypeScript)
│       ├── src/             # App router pages & components
│       ├── package.json
│       ├── tsconfig.json
│       └── Dockerfile
├── infra/
│   ├── supabase/
│   │   ├── schema.sql       # Canonical base bootstrap schema
│   │   └── migrations/      # Numbered SQL migrations (00003-00019+)
│   └── verification/        # Schema and migration test scripts
├── .github/
│   └── workflows/
│       └── ci.yml           # GitHub Actions CI workflow
├── docker-compose.yml       # Docker Compose orchestration
└── README.md
```

---

## 📝 License

This project is licensed under the MIT License – see the [LICENSE](LICENSE) file for details.
