# CreatorOS — Complete Creator Intelligence Architecture

## 1. System Topology & Flow

The canonical CreatorOS Intelligence Architecture links creator declarations, social content ingestion, statistical evidence, dynamic DNA, and downstream content generation into an unbroken closed loop:

```
                         ┌──────────────────────┐
                         │      CREATOR         │
                         └──────────┬───────────┘
                                    │
                   ┌────────────────┴────────────────┐
                   ↓                                 ↓
          ┌─────────────────┐              ┌─────────────────┐
          │ DECLARED DATA   │              │ OBSERVED DATA   │
          │                 │              │                 │
          │ niche           │              │ social_content  │
          │ audience        │              │ performance     │
          │ goals           │              │ hooks           │
          │ voice / rules   │              │ topics          │
          │ content pillars │              │ formats         │
          └────────┬────────┘              └────────┬────────┘
                   │                                │
                   └──────────────┬─────────────────┘
                                  ↓
                    ┌─────────────────────────┐
                    │   EVIDENCE ENGINE       │
                    │                         │
                    │ creator baselines       │
                    │ relative comparisons    │
                    │ deterministic features  │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │     PATTERN ENGINE      │
                    │                         │
                    │ winning / positive      │
                    │ underperforming / weak  │
                    │ emerging hypotheses     │
                    │ confidence calculation  │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │      CREATOR DNA        │
                    │                         │
                    │ 4-layer dynamic model   │
                    │ versioned in Postgres   │
                    │ learning proposals      │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │   OPPORTUNITY ENGINE    │
                    │                         │
                    │ winning topic expansion │
                    │ weak topic avoidance    │
                    │ hook variations / gaps  │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │        IDEA LAB         │
                    │                         │
                    │ bounded AI context      │
                    │ transparent ranking     │
                    │ why_this_creator        │
                    │ evidence attachment     │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │     SCRIPT STUDIO       │
                    │                         │
                    │ voice & format context  │
                    │ hook pattern synthesis  │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │  PUBLISHED CONTENT      │
                    │                         │
                    │ external publish import │
                    │ platform receipt sync   │
                    └────────────┬────────────┘
                                 ↓
                    ┌─────────────────────────┐
                    │  ATTRIBUTION SERVICE    │
                    │                         │
                    │ idea -> script -> post  │
                    │ outcome evaluation      │
                    └────────────┬────────────┘
                                 │
                                 └───────────┐
                                             ↓
                                    ┌─────────────────┐
                                    │ LEARNING ENGINE │
                                    │                 │
                                    │ idempotent runs │
                                    │ proposal queue  │
                                    └────────┬────────┘
                                             ↓
                                    LEARNING PROPOSAL
                                             ↓
                                  CREATOR APPROVAL
                                             ↓
                                    NEW DNA VERSION
                                             ↓
                                  INVERTED / ADAPTED
                                    FUTURE IDEAS
```

---

## 2. Component Directory & Responsibilities

| Component | Canonical Class / Module | Primary Responsibility |
| :--- | :--- | :--- |
| **Evidence Engine** | `EvidenceEngine` (`app.services.evidence_engine`) | Computes creator medians, extracts structured features, creates atomic comparison records. |
| **Pattern Engine** | `CreatorLearningService._aggregate_patterns` | Groups evidence by feature key, calculates lift, evaluates sample size and bounded confidence. |
| **Attribution Service** | `AttributionService` (`app.services.attribution_service`) | Maintains deterministic mapping from idea $\to$ script $\to$ social content $\to$ performance snapshots. |
| **Idea Intelligence** | `IdeaIntelligenceService` (`app.services.idea_intelligence_service`) | Synthesizes bounded context, generates opportunities, ranks ideas, attaches evidence IDs. |
| **Creator DNA Store** | `CreatorProfilesRepository` & `creator_dna_versions` | Persists versioned DNA states, declared preferences, and audit history. |
| **Proposal Manager** | `LearningProposalRepository` (`app.repos.learning_proposal_repo`) | Manages pending human-in-the-loop proposals for creator review. |

---

## 3. Strict Boundary: Deterministic vs. Generative Intelligence

A core tenet of the architecture is that **generative models never invent facts, statistics, or baselines**.

```
┌──────────────────────────────────────┐  ┌──────────────────────────────────────┐
│        DETERMINISTIC LAYER           │  │          GENERATIVE (LLM) LAYER      │
├──────────────────────────────────────┤  ├──────────────────────────────────────┤
│ - Raw view counts & watch times      │  │ - Natural-language idea formulation  │
│ - Creator-relative medians           │  │ - Script drafting & body dialogue    │
│ - Relative deltas (e.g., +140% lift) │  │ - Nuanced semantic angle formulation │
│ - Sample size counts                 │  │ - Tone adaptation & voice matching   │
│ - Deterministic hook/format labels   │  │ - Synthesis of creative hooks        │
│ - Ranking math & confidence scores   │  │                                      │
└──────────────────────────────────────┘  └──────────────────────────────────────┘
                   │                                         ▲
                   └─────────── Structured Context ──────────┘
                                (Zero Hallucination)
```

1. The Deterministic Layer extracts features, calculates medians, and builds the fact base.
2. The AI Context Builder assembles a compact, bounded JSON payload.
3. The LLM creates ideas and scripts strictly constrained to the supplied evidence.
4. If an LLM hallucination occurs, downstream validation drops or overrides unsupported numeric claims.
