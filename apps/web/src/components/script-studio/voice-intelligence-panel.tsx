import Link from "next/link";

import type { GeneratedScriptOut } from "../../lib/api/types";
import {
  clampConfidence,
  getConfidenceColor,
  getDisabledReasonExplanation,
  getPatternLabel,
  getRetrievalStrengthLabel,
  TRAINING_CTA,
} from "../../lib/voice/voice-display";

// ---------------------------------------------------------------------------
// Radial confidence gauge (SVG)
// ---------------------------------------------------------------------------

function ConfidenceGauge({ value }: { value: number }) {
  const clamped = clampConfidence(value);
  const color = getConfidenceColor(clamped);
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;

  const strokeColor =
    color === "emerald"
      ? "#34d399"
      : color === "amber"
        ? "#fbbf24"
        : "#94a3b8";

  const glowColor =
    color === "emerald"
      ? "rgba(52,211,153,0.25)"
      : color === "amber"
        ? "rgba(251,191,36,0.2)"
        : "rgba(148,163,184,0.15)";

  return (
    <div className="relative flex items-center justify-center" style={{ width: 96, height: 96 }}>
      <svg width="96" height="96" viewBox="0 0 96 96" className="-rotate-90">
        {/* Background ring */}
        <circle
          cx="48"
          cy="48"
          r={radius}
          fill="none"
          stroke="rgba(148,163,184,0.12)"
          strokeWidth="6"
        />
        {/* Value arc */}
        <circle
          cx="48"
          cy="48"
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{
            filter: `drop-shadow(0 0 6px ${glowColor})`,
            transition: "stroke-dashoffset 0.8s ease-out",
          }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-xl font-bold text-white">{clamped}%</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Retrieval strength badge
// ---------------------------------------------------------------------------

function StrengthBadge({ strength }: { strength: string }) {
  const display = getRetrievalStrengthLabel(strength);

  const colorMap = {
    emerald: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
    amber: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    slate: "border-white/10 bg-white/5 text-slate-400",
  };

  return (
    <div className="space-y-2">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${colorMap[display.color]}`}
      >
        <span
          className={`inline-block h-1.5 w-1.5 rounded-full ${
            display.color === "emerald"
              ? "bg-emerald-400"
              : display.color === "amber"
                ? "bg-amber-400"
                : "bg-slate-500"
          }`}
        />
        {display.label}
      </span>
      <p className="text-xs text-slate-400">{display.description}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pattern pills
// ---------------------------------------------------------------------------

function PatternPills({ patterns }: { patterns: string[] }) {
  if (!patterns.length) return null;

  const primary = patterns[0];
  const secondary = patterns.length > 1 ? patterns[1] : null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Voice Patterns
      </p>
      <div className="flex flex-wrap gap-2">
        <span className="rounded-lg border border-cyan-400/25 bg-cyan-400/10 px-2.5 py-1 text-xs font-medium text-cyan-200">
          {getPatternLabel(primary)}
        </span>
        {secondary ? (
          <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-slate-300">
            {getPatternLabel(secondary)}
          </span>
        ) : null}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Vocabulary section (Upgrade 7: future-proof shell)
// ---------------------------------------------------------------------------

function VocabularySection() {
  return (
    <section data-vocab-mode="preview" className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Vocabulary Hints
      </p>
      <div className="rounded-xl border border-dashed border-white/10 bg-white/[0.02] px-4 py-3">
        <p className="text-xs text-slate-500">
          Vocabulary-level guidance is coming soon. Upload more scripts to help
          CreatorOS learn your signature phrases.
        </p>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Training CTA (Upgrade 3)
// ---------------------------------------------------------------------------

function TrainingCallToAction() {
  return (
    <Link
      href={TRAINING_CTA.href}
      className="group flex items-center justify-between rounded-xl border border-cyan-400/20 bg-gradient-to-r from-cyan-500/10 to-emerald-500/10 px-4 py-3.5 transition hover:border-cyan-400/35 hover:from-cyan-500/15 hover:to-emerald-500/15"
    >
      <div>
        <p className="text-sm font-semibold text-white">
          {TRAINING_CTA.headline}
        </p>
        <p className="mt-0.5 text-xs text-slate-300">
          {TRAINING_CTA.description}
        </p>
      </div>
      <span className="text-lg text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-white">
        →
      </span>
    </Link>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

type VoiceIntelligencePanelProps = {
  script: GeneratedScriptOut | null;
};

export function VoiceIntelligencePanel({ script }: VoiceIntelligencePanelProps) {
  if (!script) return null;

  const isDisabled = script.retrieval_strength === "disabled" || !script.retrieval_strength;
  const showTrainingCta =
    script.voice_disabled_reason === "no_voice_data" || script.prior_script_count === 0;

  // ── Disabled state ──
  if (isDisabled) {
    const reasonText = getDisabledReasonExplanation(
      script.voice_disabled_reason || "no_voice_data",
    );

    return (
      <section
        id="voice-intelligence-panel"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"
      >
        <p className="text-sm font-semibold text-white">Voice Intelligence</p>

        <div className="mt-4 space-y-4">
          <StrengthBadge strength="disabled" />

          {reasonText ? (
            <div className="rounded-xl border border-white/5 bg-white/[0.02] px-4 py-3">
              <p className="text-xs leading-relaxed text-slate-400">
                {reasonText}
              </p>
            </div>
          ) : null}

          {showTrainingCta ? <TrainingCallToAction /> : null}
        </div>
      </section>
    );
  }

  // ── Active state ──
  return (
    <section
      id="voice-intelligence-panel"
      className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"
    >
      <p className="text-sm font-semibold text-white">Voice Intelligence</p>

      <div className="mt-4 space-y-5">
        {/* Voice Confidence Used (Upgrade 1) */}
        <div className="flex items-center gap-4">
          <ConfidenceGauge value={script.voice_confidence_used} />
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
              Voice Confidence Used
            </p>
            <p className="mt-1 text-sm text-slate-200">
              Applied at {clampConfidence(script.voice_confidence_used)}%
              confidence to this script.
            </p>
          </div>
        </div>

        {/* Retrieval Strength (Upgrade 2) */}
        <StrengthBadge strength={script.retrieval_strength} />

        {/* Pattern Pills (Upgrade 4) */}
        <PatternPills patterns={script.top_patterns_used ?? []} />

        {/* Vocabulary Section (Upgrade 7) */}
        <VocabularySection />

        {/* Metadata footer */}
        <div className="space-y-1 border-t border-white/5 pt-3">
          <p className="text-xs text-slate-400">
            Trained on{" "}
            <span className="font-medium text-slate-200">
              {script.prior_script_count}
            </span>{" "}
            scripts ·{" "}
            <span className="font-medium text-slate-200">
              {script.retrieved_chunk_count}
            </span>{" "}
            chunks used
          </p>
          {script.dominant_tone_used ? (
            <p className="text-xs text-slate-400">
              Dominant tone:{" "}
              <span className="font-medium text-slate-200">
                {script.dominant_tone_used}
              </span>
            </p>
          ) : null}
        </div>

        {/* Training CTA if script count is low */}
        {script.prior_script_count < TRAINING_CTA.minScriptsForFull ? (
          <TrainingCallToAction />
        ) : null}
      </div>
    </section>
  );
}
