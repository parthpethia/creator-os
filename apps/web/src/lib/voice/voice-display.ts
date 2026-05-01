/**
 * Sprint 4.5: Centralized voice display utilities.
 *
 * Converts raw backend values into creator-friendly display strings.
 * All 7 UX upgrades funnel through here — no display logic in components.
 */

// ---------------------------------------------------------------------------
// Upgrade 2: Human-readable retrieval strength labels
// ---------------------------------------------------------------------------

export type RetrievalStrengthDisplay = {
  label: string;
  color: "emerald" | "amber" | "slate";
  description: string;
};

const RETRIEVAL_STRENGTH_MAP: Record<string, RetrievalStrengthDisplay> = {
  strong: {
    label: "High voice match",
    color: "emerald",
    description: "Your voice was strongly applied to this script.",
  },
  weak: {
    label: "Limited voice match",
    color: "amber",
    description: "Some voice signal was used, but the match was partial.",
  },
  disabled: {
    label: "Voice not applied",
    color: "slate",
    description: "Voice was not used for this script.",
  },
};

export function getRetrievalStrengthLabel(
  strength: string,
): RetrievalStrengthDisplay {
  return (
    RETRIEVAL_STRENGTH_MAP[strength] ?? RETRIEVAL_STRENGTH_MAP.disabled
  );
}

// ---------------------------------------------------------------------------
// Upgrade 4: Creator-friendly pattern taxonomy
// ---------------------------------------------------------------------------

const PATTERN_LABEL_MAP: Record<string, string> = {
  question: "Curiosity Hook",
  contrarian: "Contrarian Opener",
  listicle: "List Framework",
  story: "Story Lead",
  comment_cta: "Engagement CTA",
  save_cta: "Save-Worthy CTA",
  authority_cta: "Authority CTA",
};

export function getPatternLabel(pattern: string): string {
  return PATTERN_LABEL_MAP[pattern] ?? pattern;
}

// ---------------------------------------------------------------------------
// Upgrade 5: Brand Voice maturity tiers
// ---------------------------------------------------------------------------

export type VoiceMaturityDisplay = {
  tier: "Early" | "Developing" | "Strong";
  color: "slate" | "amber" | "emerald";
  description: string;
};

export function getVoiceMaturityTier(
  sampleCount: number,
): VoiceMaturityDisplay {
  if (sampleCount >= 8) {
    return {
      tier: "Strong",
      color: "emerald",
      description:
        "Your voice profile is strong. Scripts will sound like you.",
    };
  }
  if (sampleCount >= 3) {
    return {
      tier: "Developing",
      color: "amber",
      description:
        "CreatorOS is learning your patterns. Keep uploading to strengthen your voice.",
    };
  }
  return {
    tier: "Early",
    color: "slate",
    description: "Upload more scripts to build your voice profile.",
  };
}

// ---------------------------------------------------------------------------
// Upgrade 6: Humanized voice_disabled_reason explanations
// ---------------------------------------------------------------------------

const DISABLED_REASON_MAP: Record<string, string> = {
  no_voice_data:
    "CreatorOS hasn't learned your voice yet. Upload your best-performing scripts to get started.",
  low_similarity:
    "Your voice profile didn't closely match this topic. Try a topic closer to your usual content, or upload more scripts.",
  ab_override_off:
    "Voice matching was turned off for this generation. Enable it to apply your unique style.",
};

export function getDisabledReasonExplanation(reason: string): string {
  if (!reason) return "";
  return (
    DISABLED_REASON_MAP[reason] ??
    "Voice was not applied for this generation."
  );
}

// ---------------------------------------------------------------------------
// Upgrade 3: Training CTA configuration
// ---------------------------------------------------------------------------

export const TRAINING_CTA = {
  headline: "Train your voice",
  description: "Upload 5+ scripts to improve CreatorOS voice learning",
  href: "/dashboard/upload-scripts",
  minScriptsForFull: 5,
} as const;

// ---------------------------------------------------------------------------
// Confidence display helpers
// ---------------------------------------------------------------------------

/** Clamp confidence to valid range for display. */
export function clampConfidence(value: number): number {
  return Math.max(0, Math.min(98, value));
}

/** Get a color token for a confidence percentage. */
export function getConfidenceColor(value: number): string {
  if (value >= 70) return "emerald";
  if (value >= 40) return "amber";
  return "slate";
}
