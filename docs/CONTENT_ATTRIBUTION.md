# Content Attribution & Lineage Engine

## 1. Overview
The Content Attribution Engine (`AttributionService` in `app.services.attribution_service`) solves the critical architectural gap where recommendations were previously disconnected from published content and real performance outcomes.

---

## 2. The Unbroken Lineage Chain
CreatorOS enforces full end-to-end lineage tracing across five distinct entities:

```
┌─────────────────┐
│ generated_ideas │ (UUID)
└────────┬────────┘
         │ 1:N
         ▼
┌───────────────────┐
│ generated_scripts │ (idea_id)
└────────┬──────────┘
         │ 1:1
         ▼
┌──────────────────────┐
│ publication_records  │ (social_account_id, platform_content_id)
└────────┬─────────────┘
         │ 1:1
         ▼
┌─────────────────┐
│ social_content  │ (generated_script_id, attribution_method)
└────────┬────────┘
         │ 1:N
         ▼
┌─────────────────────────────────┐
│ content_performance_snapshots   │ (views, retention, engagement)
└─────────────────────────────────┘
```

---

## 3. Attribution Methods

### 1. Explicit Direct Publishing
When content is published directly from CreatorOS via connected platform integrations:
- `publishing_service` attaches `generated_scripts.id` directly to the `publication_receipts` record.
- When `SocialContentRepository` ingests published items, it populates `social_content.generated_script_id` with `attribution_method = 'DIRECT_PUBLISH'`.

### 2. Manual External Publishing Linkage
Creators often publish content natively using mobile apps (e.g., recording on iPhone and posting to TikTok/Instagram Reels directly):
- The creator enters the external URL or selects the imported video in CreatorOS:
  > *"This published video came from Script #123."*
- Endpoint `POST /api/v1/content/{id}/attribution` invokes `AttributionService.link_script_to_social_content` with `attribution_method = 'CREATOR_CONFIRMED'`.

### 3. Deterministic Matching Fallback
- If an external video is imported with matching title, URL, or platform ID, CreatorOS links it deterministically (`attribution_method = 'DETERMINISTIC_MATCH'`).
- AI fuzzy matching is never used as the authoritative source of truth.

---

## 4. Idea Outcome Evaluation
Once a video has performance snapshots, `AttributionService.evaluate_idea_outcomes` compares the published video's metrics against the creator's median baseline at the time of publication:

| Relative Outcome | Criteria | Resulting `outcome_status` |
| :--- | :--- | :--- |
| **SUCCESS** | $\text{Views} \ge 1.25\times \text{Baseline}$ OR $\text{Retention} \ge +5.0\text{pp}$ | `SUCCESS` |
| **UNDERPERFORMED** | $\text{Views} \le 0.75\times \text{Baseline}$ OR $\text{Retention} \le -5.0\text{pp}$ | `UNDERPERFORMED` |
| **MEASURED** | Between $0.75\times$ and $1.25\times$ baseline | `MEASURED` |
| **INCONCLUSIVE** | Performance snapshots missing or insufficient watch time | `INCONCLUSIVE` |

This updates `generated_ideas.outcome_status` and feeds directly into future learning runs.
