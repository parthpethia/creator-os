/**
 * Sprint 5: Centralized audience display utilities.
 *
 * Converts raw backend audience values into creator-friendly display strings.
 * Follows the voice-display.ts pattern — no display logic in components.
 */

// ---------------------------------------------------------------------------
// Sophistication display
// ---------------------------------------------------------------------------

export type SophisticationDisplay = {
  label: string;
  color: "cyan" | "amber" | "emerald";
  description: string;
};

const SOPHISTICATION_MAP: Record<string, SophisticationDisplay> = {
  beginner: {
    label: "Learning audience",
    color: "cyan",
    description:
      "Your audience is early in their journey — they value clear, simple explanations.",
  },
  intermediate: {
    label: "Growing audience",
    color: "amber",
    description:
      "Your audience has foundational knowledge — they want actionable frameworks.",
  },
  advanced: {
    label: "Expert audience",
    color: "emerald",
    description:
      "Your audience thinks strategically — they expect depth and systems-level insight.",
  },
};

export function getSophisticationDisplay(
  level: string,
): SophisticationDisplay {
  return SOPHISTICATION_MAP[level] ?? SOPHISTICATION_MAP.intermediate;
}

// ---------------------------------------------------------------------------
// CTA psychology labels
// ---------------------------------------------------------------------------

const CTA_PSYCHOLOGY_MAP: Record<string, string> = {
  tactical: "Action-Driven",
  authority: "Authority-Led",
  community: "Community-First",
};

export function getCtaPsychologyLabel(type: string): string {
  return CTA_PSYCHOLOGY_MAP[type] ?? type;
}

// ---------------------------------------------------------------------------
// Emotional driver display
// ---------------------------------------------------------------------------

const DRIVER_EMOJI_MAP: Record<string, string> = {
  Clarity: "🎯",
  Confidence: "💪",
  Transformation: "🚀",
  Belonging: "🤝",
  Curiosity: "🔍",
  Ambition: "📈",
};

export function getDriverEmoji(driver: string): string {
  return DRIVER_EMOJI_MAP[driver] ?? "✦";
}

// ---------------------------------------------------------------------------
// Audience confidence helpers
// ---------------------------------------------------------------------------

/** Clamp audience confidence to valid display range. */
export function clampAudienceConfidence(value: number): number {
  return Math.max(0, Math.min(95, value));
}

/** Get a color token for an audience confidence percentage. */
export function getAudienceConfidenceColor(
  value: number,
): "emerald" | "amber" | "slate" {
  if (value >= 65) return "emerald";
  if (value >= 50) return "amber";
  return "slate";
}

/** Check if audience data meets the confidence threshold for display. */
export function isAudienceInsufficient(confidence: number): boolean {
  return confidence < 50;
}

// ---------------------------------------------------------------------------
// Audience CTA configuration
// ---------------------------------------------------------------------------

export const AUDIENCE_CTA = {
  headline: "Discover your audience",
  description:
    "Run Creator DNA analysis to unlock audience intelligence",
  href: "/dashboard/creator-dna",
  insufficientDataMessage:
    "Upload 5–10 more scripts so CreatorOS can confidently understand your audience.",
} as const;
