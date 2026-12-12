export type UUID = string;

export type ScriptSourceType = "file" | "paste";
export type ScriptFormat = "short-form" | "long-form" | "carousel" | "thread";
export type IdeaGoal = "growth" | "authority" | "engagement";

export type EntityBase = {
  id: UUID;
  created_at: string;
  updated_at: string;
};

export type ScriptUploadItemIn = {
  source_type: ScriptSourceType;
  file_name?: string | null;
  file_type?: string | null;
  raw_text?: string | null;
  storage_path?: string | null;
  preferred_content_style?: string | null;
};

export type ScriptUploadRequest = {
  scripts: ScriptUploadItemIn[];
};

export type UploadedScriptOut = EntityBase & {
  user_id: UUID;
  source_id?: UUID | null;
  source_type: ScriptSourceType | string;
  file_name?: string | null;
  file_type?: string | null;
  storage_path?: string | null;
  raw_text?: string | null;
  normalized_text?: string | null;
  title?: string | null;
  language?: string | null;
  content_format?: string | null;
  content_type?: string | null;
  pov_type?: string | null;
  duration_seconds?: number | null;
  transcript_segments?: Array<{ start: number; duration: number; text: string }> | null;
  understanding_json?: Record<string, any>;
  processing_status: string;
  script_word_count: number;
};

export type ScriptUploadResponse = {
  uploaded_count: number;
  scripts: UploadedScriptOut[];
};

export type DnaAnalyzeRequest = {
  refresh?: boolean;
  force?: boolean;
};

export type CreatorProfileOut = EntityBase & {
  user_id: UUID;
  tone: string;
  hook_style: string;
  hook_style_patterns: string[];
  pacing: string;
  cta_style: string;
  content_pillars: string[];
  strategic_strengths: string[];
  opportunity_gaps: string[];
  creator_rules_summary: string[];
  brand_rules?: string[];
  avoid_words?: string[];
  preferred_words?: string[];
  preferred_content_style?: string | null;
  dna_json?: Record<string, any>;
  format_dna?: Record<string, any>;
  field_provenance?: Record<string, string>;
  analysis_meta?: Record<string, any>;
  confidence_breakdown?: Record<string, any>;
  confidence_score: number;
  profile_version?: number;
};

export type CreatorProfileUpdateRequest = {
  tone?: string;
  hook_style?: string;
  pacing?: string;
  cta_style?: string;
  content_pillars?: string[];
  creator_rules_summary?: string[];
  brand_rules?: string[];
  avoid_words?: string[];
  preferred_words?: string[];
  preferred_content_style?: string | null;
};

export type DnaAnalyzeResponse = {
  profile: CreatorProfileOut;
  based_on_script_count: number;
  created_new_version?: boolean;
  reused_existing?: boolean;
  analysis_mode?: string;
};

export type DnaLatestResponse = {
  profile: CreatorProfileOut | null;
};

export type IdeasGenerateRequest = {
  count?: number;
  goal?: string | null;
  platform?: string | null;
  niche?: string | null;
  content_style?: string | null;
};

export type IdeaScoreBreakdown = {
  creator_fit: number;
  audience_fit: number;
  trend_momentum: number;
  originality: number;
  execution_difficulty: number;
  overall_opportunity: number;
};

export type IdeaOut = EntityBase & {
  user_id: UUID;
  topic_title: string;
  hook_angle: string;
  why_fits_dna: string;
  creator_alignment_rationale: string;
  recommended_format: string;
  category: string;
  strategic_goal: string;
  strategic_value_score: number;
  is_saved?: boolean;
  scores?: IdeaScoreBreakdown;
  why_this_creator?: string | null;
  why_now?: string | null;
  supporting_evidence?: Array<Record<string, any>>;
  risks?: string[];
  novelty_score?: number;
  creator_fit_score?: number;
  evidence_strength?: number;
  outcome_status?: string;
};

export type CreatorPatternOut = EntityBase & {
  user_id: UUID;
  pattern_type: string;
  pattern_key: string;
  statement: string;
  direction: "POSITIVE" | "NEGATIVE" | "NEUTRAL";
  strength: number;
  confidence: number;
  observation_count: number;
  status: "EMERGING" | "OBSERVED" | "STRONG" | "DISPUTED" | "WEAKENING" | "REJECTED";
  evidence_ids?: string[];
  source_content_ids?: string[];
  platform?: string;
  first_observed_at?: string;
  last_observed_at?: string;
  metadata?: Record<string, any>;
};

export type LearningProposalOut = EntityBase & {
  user_id: UUID;
  pattern_id?: string | null;
  proposal_text: string;
  suggested_action: string;
  status: "PENDING" | "APPROVED" | "DISMISSED";
  evidence_summary: Record<string, any>;
  reviewed_at?: string | null;
};

export type EvidenceOut = EntityBase & {
  user_id: UUID;
  source_type: string;
  source_id: string;
  metric: string;
  metric_value: number;
  baseline_value: number;
  comparison_value?: number | null;
  relative_delta: number;
  observation_count: number;
  time_window?: string | null;
  platform: string;
  metadata: Record<string, any>;
};

export type DNAIntelligenceOverview = {
  has_profile?: boolean;
  preferred_content_style?: string | null;
  declared_identity: Record<string, any>;
  observed_behavior: Record<string, any>;
  working_patterns: CreatorPatternOut[];
  weak_patterns: CreatorPatternOut[];
  emerging_patterns: CreatorPatternOut[];
  active_strategy: Array<{ type: string; action: string; confidence: number; evidence_count: number }>;
  learning_proposals: LearningProposalOut[];
  dna_confidence_score: number;
  profile_version: number;
  total_evidence_count: number;
  recent_runs: any[];
  format_dna?: Record<string, any>;
  confidence_breakdown?: Record<string, any>;
  analysis_meta?: Record<string, any>;
  dna_json?: Record<string, any>;
  audience_hypothesis?: AudiencePersonaOut | null;
};

export type CustomIdeaRequest = {
  topic: string;
  goal?: string | null;
  platform?: string | null;
  format?: string | null;
};

export type IdeasGenerateResponse = {
  ideas: IdeaOut[];
  best_next_move?: IdeaOut | null;
};

export type ScriptGenerateRequest = {
  idea_id: UUID;
  selected_format: ScriptFormat;
  pov_instruction?: string | null;
  make_more_viral?: boolean;
  make_more_authority_driven?: boolean;
};

export type GeneratedScriptOut = EntityBase & {
  user_id: UUID;
  idea_id: UUID;
  selected_format: string;
  pov_instruction?: string | null;
  title: string;
  hook: string;
  body: string;
  cta: string;
  structure_json: Record<string, string[]>;
  creator_notes: string[];
  voice_match_score: number;
  tone_match_score: number;
  hook_match_score: number;
  strategic_alignment_score: number;
  export_payload: Record<string, string>;
  generation_status: string;
  // Sprint 4: Voice intelligence metadata
  voice_confidence_used: number;
  prior_script_count: number;
  retrieved_chunk_count: number;
  dominant_tone_used: string;
  top_patterns_used: string[];
  voice_context_enabled: boolean;
  retrieval_strength: string;
  voice_disabled_reason: string;
  // Sprint 5: Audience resonance metadata
  audience_sophistication: string;
  audience_resonance_themes: string[];
  audience_cta_recommendation: string;
  audience_confidence: number;
  // Sprint 6: Performance Loop
  is_published: boolean;
  published_at: string | null;
  performance_confidence: number;
  best_performing_pattern_used: string;
};

export type BrandVoiceOut = EntityBase & {
  user_id: UUID;
  name: string;
  tone_map: Record<string, number>;
  vocabulary: string[];
  sentence_style: Record<string, string>;
  sample_count: number;
  is_default: boolean;
};

export type VoiceProfileResponse = {
  voice: BrandVoiceOut | null;
};

export type ScriptGenerateResponse = {
  script: GeneratedScriptOut;
};

export type ScriptLatestResponse = {
  script: GeneratedScriptOut | null;
};

export type ScriptSaveDraftRequest = {
  script: GeneratedScriptOut;
};

export type ScriptSaveDraftResponse = {
  script: GeneratedScriptOut;
};

export type ScriptPublishRequest = {
  is_published?: boolean;
};


// ---------------------------------------------------------------------------
// Sprint 5: Audience Persona
// ---------------------------------------------------------------------------

export type AudiencePersonaOut = EntityBase & {
  user_id: UUID;
  name: string;
  sophistication_level: "beginner" | "intermediate" | "advanced";
  emotional_drivers: string[];
  pain_points: string[];
  aspiration_themes: string[];
  cta_psychology: Record<string, string>;
  resonance_themes: string[];
  messaging_recommendations: string[];
  platforms: string[];
  confidence_score: number;
  is_hypothesis?: boolean;
  inference_method?: string;
  creator_overrides?: Record<string, string>;
};

export type AudienceUpdateRequest = {
  name?: string;
  sophistication_level?: "beginner" | "intermediate" | "advanced";
  emotional_drivers?: string[];
  pain_points?: string[];
  aspiration_themes?: string[];
  resonance_themes?: string[];
  messaging_recommendations?: string[];
  platforms?: string[];
};

export type AudienceAnalyzeResponse = {
  persona: AudiencePersonaOut;
  based_on_script_count: number;
  input_signals_used: Record<string, unknown>;
};

export type AudienceLatestResponse = {
  persona: AudiencePersonaOut | null;
};

// ---------------------------------------------------------------------------
// Sprint 6: Performance Loop
// ---------------------------------------------------------------------------

export type PerformanceSnapshotIn = {
  generated_script_id: UUID;
  snapshot_type: "day1" | "day7" | "day30" | "custom";
  creator_goal: "growth" | "authority" | "conversion" | "community";
  views: number;
  retention: number;
  saves: number;
  comments: number;
  ctr: number;
  shares: number;
  raw_payload?: Record<string, unknown> | null;
};

export type PerformanceSnapshotOut = EntityBase & {
  user_id: UUID;
  generated_script_id: UUID;
  snapshot_type: string;
  creator_goal: string;
  views: number;
  retention: number;
  saves: number;
  comments: number;
  ctr: number;
  shares: number;
  reach_score: number;
  resonance_score: number;
  raw_payload?: Record<string, unknown> | null;
};

export type PerformanceIntelligenceOut = {
  best_pattern: string;
  worst_pattern: string;
  winning_hooks: string[];
  cta_insights: string;
  audience_resonance_insights: string;
  strategic_recommendations: string[];
  confidence_score: number;
  reach_score: number;
  resonance_score: number;
  ai_win_rate?: number;
  baseline_win_rate?: number;
  surprise_winners_count?: number;
  insufficient_data: boolean;
};

// ---------------------------------------------------------------------------
// Sprint 6.5: Comparisons
// ---------------------------------------------------------------------------

export type ComparisonVariantOut = EntityBase & {
  comparison_id: UUID;
  generation_mode: "baseline" | "voice_only" | "voice_audience" | "performance_optimized";
  generated_script_id: UUID | null;
  generation_duration_ms: number | null;
  predicted_reach_score: number | null;
  predicted_resonance_score: number | null;
  predicted_weighted_score: number | null;
  is_baseline_pure: boolean;
  baseline_purity_log: string | null;
  script: GeneratedScriptOut | null;
};

export type ComparisonOut = EntityBase & {
  user_id: UUID;
  idea_id: UUID;
  status: "generating" | "completed" | "abandoned";
  first_mode_viewed: string | null;
  last_mode_viewed: string | null;
  recommended_variant_id: UUID | null;
  recommendation_confidence: number | null;
  recommendation_reason: string | null;
  selected_variant_id: UUID | null;
  selection_reason: string | null;
  not_selected_reason: string | null;
  variants: ComparisonVariantOut[];
};

export type ComparisonGenerateRequest = {
  idea_id: UUID;
  selected_format: ScriptFormat;
  pov_instruction?: string | null;
};

export type ComparisonActionRequest = {
  action: "select" | "abandon" | "view";
  variant_id?: UUID | null;
  selection_reason?: string | null;
  not_selected_reason?: string | null;
  first_mode_viewed?: string | null;
  last_mode_viewed?: string | null;
};

export type ModePerformanceOut = {
  mode: string;
  times_recommended: number;
  times_selected: number;
  average_reach_score: number;
  average_resonance_score: number;
};

export type SurpriseWinnerOut = {
  comparison_id: UUID;
  idea_id: UUID;
  recommended_mode: string;
  selected_mode: string;
  selection_reason: string | null;
  created_at: string;
};

export type ComparativeIntelligenceStatsOut = {
  total_comparisons: number;
  completed_comparisons: number;
  ai_vs_creator_match_rate: number;
  surprise_winners: SurpriseWinnerOut[];
  mode_performance: ModePerformanceOut[];
};

// ---------------------------------------------------------------------------
// Sprint 7: Trend Intelligence
// ---------------------------------------------------------------------------

export type TrendSignalOut = {
  id: UUID;
  source: string;
  topic: string;
  description: string | null;
  url: string | null;
  trend_score: number;
  momentum_score: number;
  niche: string | null;
  fetched_at: string;
  expires_at: string | null;
  metadata: Record<string, unknown>;
};

export type TrendRefreshResponse = {
  status: "completed" | "partial" | "failed";
  sources_attempted: string[];
  sources_succeeded: string[];
  sources_failed: string[];
  total_signals_ingested: number;
  errors: string[];
};

export type SourceHealthOut = {
  source: string;
  last_run_at: string | null;
  last_success: boolean | null;
  last_error: string | null;
  signals_last_ingested: number;
};

export type TrendHealthOut = {
  status: "healthy" | "degraded" | "stale" | "no_data";
  total_active_signals: number;
  freshest_signal_at: string | null;
  sources: SourceHealthOut[];
};

// ---------------------------------------------------------------------------
// Sprint 7 Phase 2: Trend-to-Creator Intelligence Matching
// ---------------------------------------------------------------------------

export type TrendMatchOut = {
  id: UUID;
  user_id: UUID;
  trend_signal_id: UUID;
  creator_profile_id: UUID | null;
  relevance_score: number;
  opportunity_score: number;
  saturation_score: number;
  dna_alignment_score: number;
  audience_alignment_score: number;
  strategic_reason: string;
  recommended_content_format: string;
  confidence_level: "low" | "medium" | "high";
  trend_topic: string;
  trend_source: string;
  trend_score: number;
  trend_url: string | null;
  trend_fetched_at: string | null;
  match_metadata: Record<string, unknown>;
  created_at: string | null;
  updated_at: string | null;
};

export type TrendMatchExplanationOut = {
  match_id: UUID;
  trend_topic: string;
  trend_source: string;
  relevance_score: number;
  opportunity_score: number;
  saturation_score: number;
  dna_alignment_score: number;
  audience_alignment_score: number;
  strategic_reason: string;
  recommended_content_format: string;
  confidence_level: "low" | "medium" | "high";
  niche_overlap_explanation: string;
  tone_compatibility_explanation: string;
  hook_alignment_explanation: string;
  audience_fit_explanation: string;
  format_rationale: string;
  saturation_warning: string;
  insufficient_data_warnings: string[];
};

export type TrendMatchRefreshResponse = {
  status: "completed" | "partial" | "failed" | "no_data";
  matches_generated: number;
  matches_skipped_low_fit: number;
  trends_evaluated: number;
  creator_data_available: boolean;
  audience_data_available: boolean;
  confidence_summary: string;
  errors: string[];
};

// ---------------------------------------------------------------------------
// Sprint 7 Phase 3: Opportunity Expansion Engine
// ---------------------------------------------------------------------------

export type OpportunityExpansionOut = {
  id: UUID;
  trend_match_id: UUID;
  user_id: UUID;
  expansion_type: string;
  angle_title: string;
  hook_angle: string;
  strategic_positioning: string;
  differentiation_reason: string;
  recommended_cta: string;
  content_structure: Record<string, unknown>;
  novelty_score: number;
  saturation_risk: number;
  alignment_score: number;
  created_at: string | null;
};

export type OpportunityExpansionExplanationOut = {
  expansion_id: UUID;
  trend_match_id: UUID;
  expansion_type: string;
  angle_title: string;
  why_this_angle: string;
  differentiation_reason: string;
  strategic_positioning: string;
  novelty_score: number;
  saturation_risk: number;
  alignment_score: number;
  dna_alignment_detail: string;
  audience_fit_detail: string;
  confidence_level: "low" | "medium" | "high";
  warnings: string[];
};

export type OpportunityExpansionGenerateResponse = {
  status: "completed" | "partial" | "failed" | "weak_dna";
  expansions_generated: number;
  generic_angles_filtered: number;
  low_novelty_detected: number;
  trend_match_id: UUID;
  confidence_level: "low" | "medium" | "high";
  confidence_summary: string;
  warnings: string[];
  errors: string[];
};

export type WorkspaceStateOut = {
  user_id: UUID;
  onboarding_status:
    | "empty"
    | "not_started"
    | "profile_created"
    | "content_uploaded"
    | "content_processing"
    | "content_ready"
    | "dna_processing"
    | "dna_generated"
    | "ready"
    | "completed";
  profile_complete: boolean;
  platform_connected: boolean;
  corpus_ready: boolean;
  dna_status: "pending" | "processing" | "ready" | "failed";
  dna_version: number;
  preferred_content_style?: string | null;
  last_processed_at?: string | null;
  last_error?: string | null;
  first_ideas_generated: boolean;
  first_script_created: boolean;
  created_at?: string | null;
  updated_at?: string | null;
};

export type WorkspaceStateUpdateIn = Partial<Omit<WorkspaceStateOut, "user_id" | "created_at" | "updated_at">>;

export type SectionRewriteRequest = {
  section: "hook" | "body" | "cta" | "b_roll";
  current_text: string;
  instruction: string;
  idea_id?: UUID;
};

export type SectionRewriteResponse = {
  section: string;
  rewritten_text: string;
  alternatives: string[];
  explanation: string;
};

export type ScriptAuditIssue = {
  section: string;
  issue: string;
  severity: "low" | "medium" | "high";
};

export type ScriptAuditRecommendation = {
  id: string;
  target_section: string;
  actionable_fix: string;
  proposed_text: string;
};

export type ScriptAuditResponse = {
  overall_score: number;
  hook_score: number;
  retention_risk: "low" | "medium" | "high";
  dna_fidelity: number;
  clarity_score: number;
  cta_score: number;
  issues: ScriptAuditIssue[];
  recommendations: ScriptAuditRecommendation[];
};

export type ScriptUpdateRequest = {
  title?: string;
  hook?: string;
  body?: string;
  cta?: string;
  structure_json?: Record<string, string[]>;
};



