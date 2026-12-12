import assert from "node:assert/strict";
import test from "node:test";

import {
  mapContentSourceToUploadItem,
  resolveRetryStrategy,
  summarizeCorpusState,
} from "../upload/rehydrate.ts";
import { buildDnaDashboardSummary, formatConfidenceExplanation } from "../dna/view-helpers.ts";

test("rehydrates persisted content sources including format, pov, and failed YouTube retry strategy", () => {
  const readyYt = mapContentSourceToUploadItem({
    id: "src-1",
    source_type: "youtube",
    source_url: "https://youtu.be/abc123",
    title: "Timestamped Creator Breakdown",
    raw_content: "Hook line here",
    status: "ready",
    processing_status: "completed",
    content_id: "cnt-1",
    content_format: "long_form",
    content_type: "long_video",
    pov_type: "first_person",
    duration_seconds: 420,
    retry_count: 0,
    error: null,
  });

  assert.equal(readyYt.status, "ready");
  assert.equal(readyYt.source, "youtube");
  assert.equal(readyYt.contentFormat, "long_form");
  assert.equal(readyYt.povType, "first_person");
  assert.equal(readyYt.serverId, "cnt-1");

  const failedYt = mapContentSourceToUploadItem({
    id: "src-2",
    source_type: "youtube",
    source_url: "https://www.youtube.com/watch?v=xyz",
    title: "Failed YT",
    status: "failed",
    processing_status: "failed",
    retry_count: 1,
    error: "Temporary network timeout",
  });

  assert.equal(failedYt.status, "failed");
  assert.equal(resolveRetryStrategy(failedYt), "source_retry");
  assert.equal(failedYt.error, "Temporary network timeout");

  const summary = summarizeCorpusState([readyYt, failedYt], {
    corpus_ready: true,
    onboarding_status: "content_ready",
    dna_status: "pending",
  });
  assert.equal(summary.readyCount, 1);
  assert.equal(summary.failedCount, 1);
  assert.equal(summary.processingCount, 0);
  assert.equal(summary.canAnalyzeDna, true);
});

test("blocks Analyze CTA while uploads are actively processing", () => {
  const uploading = mapContentSourceToUploadItem({
    id: "src-3",
    source_type: "pdf",
    title: "Guide.pdf",
    status: "processing",
    processing_status: "processing",
  });

  const summary = summarizeCorpusState([uploading], {
    corpus_ready: true,
    onboarding_status: "content_processing",
    dna_status: "pending",
  });
  assert.equal(summary.processingCount, 1);
  assert.equal(summary.canAnalyzeDna, false);
});

test("Creator DNA dashboard returns empty state instead of hardcoded 85% or fake pillars", () => {
  const emptySummary = buildDnaDashboardSummary(null, null);
  assert.equal(emptySummary.hasProfile, false);
  assert.equal(emptySummary.confidenceScore, null);
  assert.equal(emptySummary.tone, null);
  assert.deepEqual(emptySummary.pillars, []);
  assert.equal(emptySummary.profileVersion, 0);

  const confEmpty = formatConfidenceExplanation(null, null);
  assert.equal(confEmpty.score, null);
  assert.match(confEmpty.explanation, /Upload scripts/i);
});

test("Creator DNA dashboard preserves format separation and sample explanation", () => {
  const profile = {
    id: "prof-1",
    user_id: "user-1",
    created_at: "2026-12-12T00:00:00Z",
    updated_at: "2026-12-12T00:00:00Z",
    tone: "Direct, Analytical",
    hook_style: "Contrarian contrast",
    hook_style_patterns: ["Problem opener"],
    pacing: "Brisk and structured",
    cta_style: "Save CTA",
    content_pillars: ["Creator Systems"],
    strategic_strengths: ["Concrete benchmarks"],
    opportunity_gaps: ["Story transitions"],
    creator_rules_summary: ["Keep intros concise"],
    confidence_score: 74,
    profile_version: 3,
    format_dna: {
      short_form: { summary: "Fast 2-second hooks", sample_count: 5 },
      long_form: { summary: "Deep case studies", sample_count: 3 },
      pov: { dominant_pov: "first_person", narrative_use: "Personal case study framing" },
    },
    analysis_meta: { analysis_mode: "llm_hybrid", sample_count: 8 },
    confidence_breakdown: { independent_examples: 8, format_diversity: 2, confidence_label: "Strong" },
  };

  const summary = buildDnaDashboardSummary(profile, null);
  assert.equal(summary.hasProfile, true);
  assert.equal(summary.confidenceScore, 74);
  assert.equal(summary.analysisModeLabel, "Semantic AI + Evidence");
  assert.match(summary.confidenceExplanation, /Based on 8 uploaded content items across 2 content formats/);
  assert.equal(summary.formatDna.shortForm?.sample_count, 5);
  assert.equal(summary.formatDna.longForm?.sample_count, 3);
  assert.equal(summary.formatDna.pov?.dominant_pov, "first_person");
});
