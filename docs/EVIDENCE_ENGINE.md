# Deterministic Evidence Engine

## 1. Overview
The Deterministic Evidence Engine (`EvidenceEngine` in `app.services.evidence_engine`) is the mathematical foundation of CreatorOS. It is responsible for calculating creator-relative baselines, extracting structured features from published content, and producing traceable, immutable evidence records.

---

## 2. Creator-Relative Baselines vs. Global Averages
CreatorOS strictly rejects comparing creators against global platform averages (e.g., claiming 10,000 views is "good" or "bad" generically). 

Instead, CreatorOS calculates **creator-specific medians** across the creator's personal history:
- **`median_views`**: Typical viewership scale for this creator.
- **`median_retention`**: Typical average view percentage (`avg_view_percentage`).
- **`median_engagement_rate`**: Typical engagement percentage `(likes + comments + shares + saves) / views * 100`.
- **`median_watch_time`**: Typical total watch time seconds.

### Why Medians Instead of Means?
Social platform performance is power-law distributed with heavy right skew. A single viral outlier (e.g., one video reaching 1,500,000 views while baseline is 8,000 views) severely distorts the arithmetic mean, falsely elevating the baseline and causing normal videos to look like failures. The median provides a stable, robust baseline resistant to viral outliers.

---

## 3. Deterministic Feature Extraction
`EvidenceEngine.extract_features` extracts structured metadata without calling generative LLMs:

```python
{
    "hook_type": "QUESTION" | "CONTRARIAN" | "STORY" | "PROBLEM" | "CURIOSITY_GAP" | "STATISTIC" | "STATEMENT",
    "format": "short-form" | "long-form",
    "duration_bucket": "<30s" | "30-45s" | "45-60s" | "60-90s" | ">90s",
    "topic": "primary_keyword"
}
```

- **Hook Classification**: Evaluates pattern precedence (specific patterns like story or contrarian keywords take precedence over general interrogatives).
- **Format & Duration Buckets**: Evaluates `duration_seconds` against standard short-form thresholds ($\le 60$s) and specific pacing buckets.
- **Topic Extraction**: Extracts meaningful noun/keyword tokens while filtering out common stopwords (`"this"`, `"that"`, `"most"`, `"fail"`, etc.).

---

## 4. Evidence Data Model
Each evidence point is persisted in Postgres table `creator_evidence`:

```sql
CREATE TABLE creator_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    source_type TEXT NOT NULL,         -- 'CONTENT', 'PERFORMANCE_SNAPSHOT', 'FEEDBACK'
    source_id TEXT NOT NULL,           -- UUID of social_content or snapshot
    metric TEXT NOT NULL,              -- 'views', 'retention', 'engagement'
    metric_value DOUBLE PRECISION,     -- Raw observed value (e.g. 24000 views)
    baseline_value DOUBLE PRECISION,   -- Creator baseline (e.g. 10000 views)
    comparison_value DOUBLE PRECISION, -- Multiplier (e.g. 2.4x) or diff (+18.0)
    relative_delta DOUBLE PRECISION,   -- Fractional lift (e.g. +1.40)
    observation_count INT DEFAULT 1,
    time_window TEXT DEFAULT 'all_time',
    platform TEXT DEFAULT 'all',
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Traceability Guarantee
Every claim made by CreatorOS links directly to a list of `creator_evidence.id` records, which link to `source_id` (the published video), allowing the creator to click any claim in the dashboard and drill down to the exact supporting videos.
