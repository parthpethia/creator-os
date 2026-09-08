# Closed-Loop Learning Engine & Human-in-the-Loop Feedback

## 1. Overview
The Closed-Loop Learning Engine (`CreatorLearningService` in `app.services.creator_learning_service`) is the core mechanism that turns published outcomes into updated Creator DNA. It ensures that performance data dynamically updates future recommendations.

---

## 2. The 10-Step Closed Loop

The complete learning loop executes across 10 deterministic steps:

```
1. IDEA GENERATION: Live Idea Lab generates personalized idea with attached evidence.
        ↓
2. SCRIPT PRODUCTION: Script Studio drafts script incorporating winning hook & format.
        ↓
3. PUBLICATION: Content published directly or externally via platform receipts.
        ↓
4. PERFORMANCE INGESTION: Time-series snapshots synced to content_performance_snapshots.
        ↓
5. DETERMINISTIC FEATURE EXTRACTION: Evidence Engine extracts topic, hook, format, duration.
        ↓
6. BASELINE EVALUATION: Snapshot metrics compared against personal medians.
        ↓
7. PATTERN DETECTION: Statistical aggregation groups observations and computes lift.
        ↓
8. LEARNING PROPOSAL: Proposal generated for creator review when confidence is high.
        ↓
9. CREATOR APPROVAL: Creator approves proposal; DNA version increments in Postgres.
        ↓
10. ADAPTIVE FUTURE RECOMMENDATIONS: Subsequent Idea Lab runs immediately favor the new pattern.
```

---

## 3. Signal States & Mathematical Confidence Model

CreatorOS separates observation from hypothesis and established pattern to prevent premature overfitting:

```
┌────────────────────────────────────────────────────────┐
│ < 3 observations                                       │
│ ➔ EMERGING: Early hypothesis, no strategic claims      │
├────────────────────────────────────────────────────────┤
│ 3 - 7 observations                                     │
│ ➔ OBSERVED: Statistically consistent, moderate signal   │
├────────────────────────────────────────────────────────┤
│ 8+ observations + Confidence >= 0.65                   │
│ ➔ STRONG: High confidence, triggers learning proposal  │
├────────────────────────────────────────────────────────┤
│ Recent regression over time                            │
│ ➔ WEAKENING: Lift dropping below baseline              │
└────────────────────────────────────────────────────────┘
```

### Confidence Formulation
Confidence is bounded strictly in the interval $[0.15, 0.95]$ (never claiming $100\%$):

$$\text{Confidence} = \text{Sample Weight} \times \text{Consistency} \times \left(0.5 + 0.5 \cdot \text{Effect Strength}\right)$$

Where:
- $\text{Sample Weight} = \min(1.0, \frac{N_{\text{unique}}}{10})$: Scales from $0.3$ at 3 videos to $1.0$ at 10+ videos.
- $\text{Consistency} = \frac{N_{\text{matching}}}{N_{\text{sample}}}$: Fraction of observations consistent with the detected direction.
- $\text{Effect Strength} = \min(1.0, \frac{|\text{Ratio} - 1.0|}{0.5})$: Magnitude of relative lift.

---

## 4. Idempotency & Run Versioning
Every execution of the learning loop creates an audit record in `creator_learning_runs`:
- `run_id` (UUID)
- `user_id` (UUID)
- `started_at` & `completed_at`
- `observations_processed`
- `patterns_created` & `patterns_updated`
- `proposals_created`
- `status`: `'COMPLETED'` or `'FAILED'`

Running the learning loop multiple times on the same dataset converges deterministically to the same pattern and proposal state without creating duplicates.
