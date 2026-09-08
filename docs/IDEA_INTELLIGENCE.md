# Idea Intelligence Pipeline & Ranking Engine

## 1. Overview
The Idea Intelligence Pipeline replaces legacy hardcoded static templates (`IdeasService._mock_ideas`) with an evidence-informed, context-bounded generation and ranking system (`IdeaIntelligenceService` in `app.services.idea_intelligence_service`).

---

## 2. The Opportunity Engine
Between raw creator intelligence and generative ideation lies the **Opportunity Engine**. Its purpose is to answer:
> *"What strategic opportunity should this specific creator explore next?"*

Opportunity types include:
- `WINNING_TOPIC_EXPANSION`: The creator has high authority and performance in Topic X; explore an adjacent angle.
- `WINNING_HOOK_VARIATION`: The creator excels with Question hooks; apply question hooks to emerging pillars.
- `WEAK_PATTERN_AVOIDANCE`: Negative evidence indicates Topic Y consistently underperforms; deprioritize or warn against it.
- `FORMAT_EXPERIMENT`: A duration bucket or format has shown early promise; test it with high-confidence topics.
- `CONTENT_GAP`: Declared content pillars that the creator has not published content on in the last 30 days.

---

## 3. Compact Context Construction
Dumping hundreds of raw database rows into an LLM prompt wastes tokens and causes hallucination. The `IdeaContextService` generates a bounded, structured context budget ($\le 1,500$ tokens):

```json
{
  "creator_profile": {
    "niche": "SaaS / Startups",
    "tone": "Strategic, Authoritative",
    "pillars": ["Pricing Strategy", "Onboarding"]
  },
  "baselines": {
    "median_views": 10000,
    "median_retention": 50.0
  },
  "winning_patterns": [
    {
      "key": "hook:question",
      "lift": "+140% views",
      "samples": 8,
      "confidence": "High"
    }
  ],
  "weak_patterns": [
    {
      "key": "topic:motivation",
      "lift": "-50% views",
      "samples": 8
    }
  ],
  "recent_topics": ["engineering workflow"]
}
```

---

## 4. Transparent Ranking (No Fake Virality Scores)
Legacy systems claimed ideas had a "94% viral probability". CreatorOS eliminates all unsupported probabilistic claims.

Instead, every generated idea is scored using a transparent, multi-factor ranking formula:

$$\text{Rank Score} = w_1 \cdot \text{Fit} + w_2 \cdot \text{Evidence} + w_3 \cdot \text{Novelty} + w_4 \cdot \text{Goal} - w_5 \cdot \text{Penalty}$$

- **Creator Fit Score** ($0 - 100$): Alignment with declared content pillars and tone rules.
- **Evidence Strength** ($0.5 - 2.5$): Weighted boost derived from empirical lifts of matching positive patterns in `creator_patterns`.
- **Novelty Score** ($0 - 100$): Rewards angles distinct from the creator's recent 10 published posts to prevent topic saturation.
- **Goal Alignment**: Relevance to the selected session objective (`Growth`, `Authority`, `Monetization`, `Community`).
- **Negative Pattern Penalty**: Automatic 30-point reduction for ideas matching negative patterns (e.g., underperforming topics).

---

## 5. First-Class Evidence Attachment
Every idea returned by the API contains structured fields:
- `why_this_creator`: Explains the creator-specific rationale (e.g., *"Pricing content performs 2.5x your median"*).
- `why_now`: Timeliness, audience demand, or frequency gap.
- `supporting_evidence`: List of `creator_evidence.id` records backing the recommendation.
- `risks`: Qualitative considerations (e.g., *"Requires deep technical teardown"*).
