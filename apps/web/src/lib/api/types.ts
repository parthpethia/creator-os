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
};

export type ScriptUploadRequest = {
  scripts: ScriptUploadItemIn[];
};

export type UploadedScriptOut = EntityBase & {
  user_id: UUID;
  source_type: ScriptSourceType;
  file_name?: string | null;
  file_type?: string | null;
  storage_path?: string | null;
  raw_text?: string | null;
  processing_status: string;
  script_word_count: number;
};

export type ScriptUploadResponse = {
  uploaded_count: number;
  scripts: UploadedScriptOut[];
};

export type DnaAnalyzeRequest = {
  refresh?: boolean;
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
  confidence_score: number;
};

export type DnaAnalyzeResponse = {
  profile: CreatorProfileOut;
  based_on_script_count: number;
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
};

export type IdeasGenerateResponse = {
  ideas: IdeaOut[];
  best_next_move?: IdeaOut | null;
};

export type ScriptGenerateRequest = {
  idea_id: UUID;
  selected_format: ScriptFormat;
  make_more_viral?: boolean;
  make_more_authority_driven?: boolean;
};

export type GeneratedScriptOut = EntityBase & {
  user_id: UUID;
  idea_id: UUID;
  selected_format: string;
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
