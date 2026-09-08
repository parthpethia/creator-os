# Creator DNA v2 — Canonical Architecture & Dynamic Model

## 1. Executive Summary
Creator DNA v2 transforms CreatorOS from a static, heuristic profile into a dynamic, evidence-backed four-layer creator intelligence model. It transitions CreatorOS from **Level 1 Profile Personalization** into a real **Creator Intelligence System**.

Prior to v2, Creator DNA was a single JSON blob stored primarily across `creator_profiles` (with fields packed in unstructured strings like `tone_summary`), and versions were stored ephemerally in-memory. In v2, Creator DNA is formal, versioned in Postgres with auditability, and directly updated through creator-confirmed learning proposals backed by mathematical evidence.

---

## 2. The Four Canonical Layers of Creator DNA

Creator DNA is strictly divided into four distinct semantic layers to avoid collapsing declared constraints with observed performance:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        CREATOR DNA V2                                  │
├────────────────────────────────────────────────────────────────────────┤
│ Layer A: DECLARED IDENTITY                                             │
│  - Niche, Target Audience, Brand Tone Rules, Forbidden Vocabulary,     │
│    Content Pillars, Creator Goals, Explicit Constraints               │
├────────────────────────────────────────────────────────────────────────┤
│ Layer B: OBSERVED BEHAVIOR                                             │
│  - Deterministic features extracted from published content:           │
│    Hooks used, Formats used, Duration buckets, Posting Cadence         │
├────────────────────────────────────────────────────────────────────────┤
│ Layer C: LEARNED PATTERNS                                              │
│  - Empirical hypotheses and verified correlations:                     │
│    Winning topics, Underperforming hooks, Retention drivers            │
├────────────────────────────────────────────────────────────────────────┤
│ Layer D: ACTIVE STRATEGY                                               │
│  - Evidence-backed recommendations and current creator experiments:   │
│    "Test 30-45s question hooks on SaaS pricing"                       │
└────────────────────────────────────────────────────────────────────────┘
```

### Layer A — Declared Identity
- **Source**: Explicit creator inputs from onboarding, profile settings, and brand voice guidelines.
- **Authority**: Absolute on constraints. If a creator declares "No controversial clickbait", the system will never recommend controversy even if observed data indicates controversy drives higher views.
- **Fields**: `niche`, `target_audience`, `brand_rules`, `tone`, `hook_style_patterns`, `content_pillars`, `forbidden_vocabulary`.

### Layer B — Observed Behavior
- **Source**: Raw platform content imported from YouTube, Instagram, TikTok, LinkedIn, or Twitter via `SocialContentRepository`.
- **Extraction**: Deterministic extraction (`EvidenceEngine.extract_features`) producing structured labels: `hook_type`, `format`, `duration_bucket`, `topic`.
- **Purity**: Free from LLM hallucination. Observed metadata reflects real published artifacts.

### Layer C — Learned Patterns
- **Source**: Statistical aggregation across historical `content_performance_snapshots` evaluated relative to the creator's personal median baselines.
- **Entities**: Modeled in `creator_patterns`.
- **Classification**:
  - `EMERGING`: Under 3 observations; early signal, no strategic claims.
  - `OBSERVED`: 3 to 7 observations; statistical consistency with moderate confidence.
  - `STRONG`: 8+ observations with high consistency ($\ge 65\%$ confidence) and material lift ($\ge 1.15\times$ views or $\ge +5.0$ percentage points retention).
  - `WEAKENING`: Former winner experiencing performance regression over recent snapshots.
  - `REJECTED`: Creator rejected learning proposal or pattern disproved by subsequent outcomes.

### Layer D — Active Strategy
- **Source**: Intersection of verified strong patterns, content gaps, audience demand, and creator goals.
- **Outcome**: Fed into the `OpportunityEngine` and `IdeaIntelligenceService` to steer creative recommendations.

---

## 3. Schema & Persistence

Creator DNA v2 persists state across normalized Supabase Postgres tables:

1. **`creator_profiles`**: Core declared profile and aggregate scores.
2. **`creator_dna_versions`**: Immutable ledger of every versioned DNA state, recording version number, active patterns snapshot, reason for update, and evidence reference.
3. **`creator_patterns`**: Traceable, normalized representation of each detected pattern.
4. **`creator_evidence`**: Atomic, deterministic comparison records proving why each pattern exists.
5. **`learning_proposals`**: Pending and historical updates awaiting creator approval.

### Versioning Lifecycle
- Every initial profile starts at `profile_version = 1`.
- When the Evidence Engine detects a high-confidence pattern, a `LearningProposal` is queued.
- When the creator clicks **[Apply to DNA]**, `CreatorLearningService.approve_proposal` executes:
  1. Updates the proposal status to `APPROVED`.
  2. Updates declared profile strategy notes and hook style patterns.
  3. Increments `profile_version` (e.g., $v1 \to v2$).
  4. Inserts a complete snapshot row into `creator_dna_versions`.
  5. Future Idea Lab calls immediately read the updated DNA version.

---

## 4. Conflict Resolution: Declared vs. Observed
When a creator's declared preference conflicts with empirical performance (e.g., creator prefers formal lectures, but story-driven reels generate $2.2\times$ views), CreatorOS:
1. **Never silently overwrites** declared preferences.
2. Formulates a transparent **Learning Proposal**:
   > *"You prefer direct statement hooks, but question-based hooks have generated 2.4x your median views across 8 recent videos. Would you like to prioritize question hooks in future ideas?"*
3. Respects creator sovereignty: if dismissed, the proposal is marked `DISMISSED` and the creator's declared constraints remain intact.
