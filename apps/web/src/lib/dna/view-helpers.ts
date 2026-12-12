import type { CreatorProfileOut, DNAIntelligenceOverview } from "../api/types";

export type DnaDashboardSummary = {
  hasProfile: boolean;
  confidenceScore: number | null;
  confidenceLabel: string;
  confidenceExplanation: string;
  analysisModeLabel: string;
  tone: string | null;
  pacing: string | null;
  hookStyle: string | null;
  ctaStyle: string | null;
  hookPatterns: string[];
  pillars: string[];
  strengths: string[];
  opportunities: string[];
  rulesSummary: string[];
  brandRules: string[];
  avoidWords: string[];
  preferredWords: string[];
  formatDna: {
    shortForm: Record<string, any> | null;
    longForm: Record<string, any> | null;
    pov: Record<string, any> | null;
  };
  profileVersion: number;
};

export function formatConfidenceExplanation(
  profile: CreatorProfileOut | null,
  overview: DNAIntelligenceOverview | null,
): { score: number | null; label: string; explanation: string } {
  if (!profile && !overview?.has_profile) {
    return {
      score: null,
      label: "Not yet analyzed",
      explanation: "Upload scripts or YouTube transcripts and run Analyze My Creator DNA to generate your profile.",
    };
  }

  const score = overview?.dna_confidence_score ?? profile?.confidence_score ?? 0;
  const breakdown = overview?.confidence_breakdown ?? profile?.confidence_breakdown ?? {};
  const meta = overview?.analysis_meta ?? profile?.analysis_meta ?? profile?.dna_json?.analysis_meta ?? {};
  const sampleCount = breakdown.independent_examples ?? meta.sample_count ?? 0;
  const formatCount = breakdown.format_diversity ?? undefined;
  const label = breakdown.confidence_label ?? (score >= 75 ? "Strong" : score >= 50 ? "Moderate" : "Early");

  if (sampleCount > 0) {
    const baseText = `Based on ${sampleCount} uploaded content item${sampleCount === 1 ? "" : "s"}`;
    const formatNote = formatCount && formatCount > 1 ? ` across ${formatCount} content formats` : "";
    return {
      score,
      label,
      explanation: `${baseText}${formatNote}. Confidence reflects pattern consistency and evidence depth, not volume alone.`,
    };
  }

  return {
    score,
    label,
    explanation: "Derived from your uploaded creator corpus and confirmed preferences.",
  };
}

export function buildDnaDashboardSummary(
  profile: CreatorProfileOut | null,
  overview: DNAIntelligenceOverview | null,
): DnaDashboardSummary {
  const hasProfile = Boolean(profile || overview?.has_profile);
  const declared = overview?.declared_identity ?? {};
  const confidence = formatConfidenceExplanation(profile, overview);
  const dnaJson = overview?.dna_json ?? profile?.dna_json ?? {};
  const formatDnaRaw = overview?.format_dna ?? profile?.format_dna ?? dnaJson?.format_dna ?? {};
  const meta = overview?.analysis_meta ?? profile?.analysis_meta ?? dnaJson?.analysis_meta ?? {};

  const mode = meta?.analysis_mode || (profile as any)?.generation_source;
  const analysisModeLabel =
    mode === "llm_hybrid"
      ? "Semantic AI + Evidence"
      : mode === "deterministic_fallback" || mode === "mock"
        ? "Structured Fallback (No live AI key)"
        : hasProfile
          ? "Saved Profile"
          : "No analysis yet";

  return {
    hasProfile,
    confidenceScore: confidence.score,
    confidenceLabel: confidence.label,
    confidenceExplanation: confidence.explanation,
    analysisModeLabel,
    tone: profile?.tone ?? declared?.tone ?? null,
    pacing: profile?.pacing ?? declared?.pacing ?? null,
    hookStyle: profile?.hook_style ?? declared?.hook_style ?? null,
    ctaStyle: profile?.cta_style ?? declared?.cta_style ?? null,
    hookPatterns: profile?.hook_style_patterns ?? [],
    pillars: profile?.content_pillars ?? declared?.content_pillars ?? [],
    strengths: profile?.strategic_strengths ?? declared?.strategic_strengths ?? [],
    opportunities: profile?.opportunity_gaps ?? declared?.opportunity_gaps ?? [],
    rulesSummary: profile?.creator_rules_summary ?? declared?.creator_rules_summary ?? [],
    brandRules: profile?.brand_rules ?? declared?.brand_rules ?? [],
    avoidWords: profile?.avoid_words ?? declared?.avoid_words ?? [],
    preferredWords: profile?.preferred_words ?? declared?.preferred_words ?? [],
    formatDna: {
      shortForm: formatDnaRaw?.short_form ?? null,
      longForm: formatDnaRaw?.long_form ?? null,
      pov: formatDnaRaw?.pov ?? null,
    },
    profileVersion: overview?.profile_version ?? profile?.profile_version ?? 0,
  };
}
