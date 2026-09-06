# 🎯 CreatorOS: 5-Minute VC Demo Runbook & Checklist

> **Objective:** Demonstrate to an investor or creator within 5 minutes that CreatorOS is not an "AI wrapper" or another ChatGPT prompt generator, but a **closed-loop creator intelligence operating system**.

---

## 1. Environment & Pre-Flight Verification

| Component | Target URL / Port | Production Status | Local Verification Command |
| :--- | :--- | :--- | :--- |
| **Frontend Web** | `http://localhost:3000` | Next.js 15 App Router | `npm run dev` (in `apps/web`) |
| **Backend API** | `http://localhost:8000` | FastAPI 0.115+ | `python run.py` (in `apps/api`) |
| **API Docs** | `http://localhost:8000/docs` | Swagger / OpenAPI | Verify `/api/v1/system-health` |
| **AI Provider** | Ollama / Groq / OpenAI | Free-first (₹0) | `curl http://localhost:8000/api/v1/ai/health` |
| **Database** | PostgreSQL / Supabase | RLS & Tenant Isolated | Numbered migrations 00003-00020 applied |

---

## 2. Demo Persona & Synthetic Data Setup

* **Persona Name:** Alex Sharma
* **Niche:** AI + Developer Productivity
* **Primary Platform:** YouTube
* **Audience:** 18–35 year old software engineers and technical creators
* **Historical Baseline:** 25 historical scripts, 14 published videos, 184,500 views, 8 performance feedback signals

### Deterministic Seeding & Reset Commands

```bash
# Seed the Alex Sharma demo workspace
python apps/api/scripts/seed_demo.py

# Clean reset of demo data (preserves all real production accounts)
python apps/api/scripts/reset_demo.py
```

---

## 3. The 5-Minute Pitch Script & Navigation

Direct Demo URL: [`http://localhost:3000/dashboard/demo`](http://localhost:3000/dashboard/demo)

### 0:00 &mdash; The Problem (Positioning)
* **Visual:** Open `/dashboard/demo` on Step 1.
* **Talking Point:**
  > *"Every AI tool today is a one-way prompt generator. You type an idea, get generic internet consensus text, and copy-paste it. It has zero memory of how you speak, no idea what your audience actually watches, and never learns from what performed. CreatorOS is an operating system that learns how you create, finds what you should create next, helps you make it, and learns from what performs."*

### 0:30 &mdash; Creator DNA (The Moat Asset)
* **Visual:** Advance to Step 2 (Creator DNA).
* **Talking Point:**
  > *"Look at this: CreatorOS extracted Alex Sharma's exact voice signatures from his past 25 scripts. Direct, conversational, analytical. It tracks his hook DNA (questions & contrarian observations) and enforces strict brand rules like 'always show code within 15 seconds' and negative rules like 'never say guys or game-changer'. Confidence is 87% based on real data, never fake metrics."*

### 1:15 &mdash; Opportunity Intelligence (Not Random Brainstorms)
* **Visual:** Advance to Step 3 (Opportunity).
* **Talking Point:**
  > *"In the Idea Lab, you don't get '12 random ideas'. You get Opportunity Intelligence. Every card explains WHAT to make, WHY NOW (AI coding tools surged 400% in adoption), and WHY YOU (Alex's audience engages 2.2x more on productivity teardowns). It gives an explainable 94/100 score matrix."*

### 2:00 &mdash; Studio & Script Variants (Generation)
* **Visual:** Advance to Step 4 (Generate).
* **Talking Point:**
  > *"We click 'Create This'. Instead of a single generic wall of text, CreatorOS generates A/B/C variants scored by DNA fidelity: Variant A (his signature voice: 96% DNA), Variant B (high curiosity: 94% hook, 81% DNA), and Variant C (contrarian). It explains its recommendation: Variant B balances voice with audience retention."*

### 2:45 &mdash; Actionable AI Reviewer (The Demo Climax)
* **Visual:** Advance to Step 5 (Review).
* **Talking Point:**
  > *"Before recording, the AI Auditor analyzes 0-3s retention risks. It finds friction in the opening: Hook score is 72%. It pinpoints the problem: the opener explains the topic before creating curiosity. Click 'Apply Fix' &mdash; watch the hook update live, and the score jumps to 91% ↑. That is an immediate pre-recording win."*

### 3:30 &mdash; Teleprompter & Recording Time (Execution)
* **Visual:** Advance to Step 6 (Prompter) & click *"Launch Fullscreen Teleprompter"*.
* **Talking Point:**
  > *"When ready to film, open the production teleprompter. It computes estimated recording time dynamically: 1m 24s @ 140 WPM based on word count. Fullscreen auto-scroll, mirror, speed, and font controls."*

### 4:00 &mdash; Repurposing Engine (Multiplication)
* **Visual:** Advance to Step 7 (Repurpose) & click *"Open Repurposing Studio Modal"*.
* **Talking Point:**
  > *"One YouTube script immediately becomes 6 channel-native assets: an Instagram Reel cutdown, a 5-tweet X thread, a LinkedIn post, a PDF carousel, and a Shorts script &mdash; all generated strictly adhering to Creator DNA."*

### 4:30 &mdash; Performance & Learning (The Feedback Loop)
* **Visual:** Advance to Step 8 (Performance).
* **Talking Point:**
  > *"Here is what closes the loop: Performance analytics. It proves that Alex's question-based hooks outperform statements by 31%, and 3-step numbered frameworks drive 1.8x higher bookmark rates. It generates a verified strategic update to his Creator DNA."*

### 5:00 &mdash; Close (The Flywheel)
* **Visual:** Advance to Step 9 (Close).
* **Talking Point:**
  > *"Understand &rarr; Discover &rarr; Create &rarr; Review &rarr; Measure &rarr; Learn. Every piece of content published through CreatorOS makes the next piece higher-performing. That is the compounding moat."*

---

## 4. Known Limitations & Failure Handling

| Failure Scenario | Built-in Recovery Behavior |
| :--- | :--- |
| **AI Provider Offline / Rate-limited** | ProviderRouter automatically fails over: Ollama &rarr; Groq free cloud &rarr; BYOK OpenAI &rarr; graceful error toast with setup guidance. |
| **Empty User Account** | Intelligently surfaces *"CreatorOS hasn't learned your content style yet"* with 1-click CTA to upload or launch demo mode. |
| **Browser Refresh** | State is durably preserved across local continuity storage and server-backed Supabase workspace state. |
| **No Internet Access** | Local Ollama inference at `http://localhost:11434` runs 100% offline with zero external network calls. |

---

## 5. Backup Demo Path

If the local backend service cannot be started or internet connectivity is disrupted:
1. Navigate to `http://localhost:3000/dashboard/demo`.
2. The demo mode is completely self-contained with realistic client-side hydration for Alex Sharma.
3. Every step (A/B/C variant selection, 72% &rarr; 91% hook jump, teleprompter time estimate, repurposing modal) functions deterministically.
