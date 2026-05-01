import Link from "next/link";

import type { BrandVoiceOut } from "../../lib/api/types";
import {
  getPatternLabel,
  getVoiceMaturityTier,
  TRAINING_CTA,
} from "../../lib/voice/voice-display";

// ---------------------------------------------------------------------------
// Maturity tier badge
// ---------------------------------------------------------------------------

function MaturityBadge({ sampleCount }: { sampleCount: number }) {
  const maturity = getVoiceMaturityTier(sampleCount);

  const colorMap = {
    emerald: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
    amber: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    slate: "border-white/10 bg-white/5 text-slate-400",
  };

  const dotMap = {
    emerald: "bg-emerald-400",
    amber: "bg-amber-400",
    slate: "bg-slate-500",
  };

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Brand Voice Maturity
      </p>
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${colorMap[maturity.color]}`}
      >
        <span
          className={`inline-block h-1.5 w-1.5 rounded-full ${dotMap[maturity.color]}`}
        />
        {maturity.tier}
      </span>
      <p className="text-xs text-slate-400">{maturity.description}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Dominant tone extraction
// ---------------------------------------------------------------------------

function getDominantTone(toneMap: Record<string, number>): string | null {
  const entries = Object.entries(toneMap);
  if (!entries.length) return null;
  entries.sort((a, b) => b[1] - a[1]);
  return entries[0][0];
}

// ---------------------------------------------------------------------------
// Pattern pills from vocabulary
// ---------------------------------------------------------------------------

function PatternPills({ vocabulary }: { vocabulary: string[] }) {
  // Extract any recognized patterns from the vocabulary list.
  const knownPatterns = [
    "question",
    "contrarian",
    "listicle",
    "story",
    "comment_cta",
    "save_cta",
    "authority_cta",
  ];
  const detected = vocabulary.filter((v) =>
    knownPatterns.includes(v.toLowerCase()),
  );

  if (!detected.length) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Top Patterns
      </p>
      <div className="flex flex-wrap gap-2">
        {detected.slice(0, 3).map((pattern) => (
          <span
            key={pattern}
            className="rounded-lg border border-cyan-400/25 bg-cyan-400/10 px-2.5 py-1 text-xs font-medium text-cyan-200"
          >
            {getPatternLabel(pattern.toLowerCase())}
          </span>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Vocabulary preview (Upgrade 7: future-proof layout)
// ---------------------------------------------------------------------------

function VocabularyPreview({ vocabulary }: { vocabulary: string[] }) {
  // Filter out pattern keywords — show only actual vocabulary words.
  const knownPatterns = new Set([
    "question",
    "contrarian",
    "listicle",
    "story",
    "comment_cta",
    "save_cta",
    "authority_cta",
  ]);
  const words = vocabulary.filter(
    (v) => !knownPatterns.has(v.toLowerCase()),
  );

  if (!words.length) {
    return (
      <section data-vocab-mode="preview" className="space-y-2">
        <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
          Vocabulary
        </p>
        <div className="rounded-xl border border-dashed border-white/10 bg-white/[0.02] px-4 py-3">
          <p className="text-xs text-slate-500">
            Upload more scripts for CreatorOS to discover your signature words.
          </p>
        </div>
      </section>
    );
  }

  return (
    <section data-vocab-mode="preview" className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Vocabulary
      </p>
      <div className="flex flex-wrap gap-1.5">
        {words.slice(0, 8).map((word) => (
          <span
            key={word}
            className="rounded-md border border-white/8 bg-white/[0.04] px-2 py-0.5 text-xs text-slate-300"
          >
            {word}
          </span>
        ))}
        {words.length > 8 ? (
          <span className="px-2 py-0.5 text-xs text-slate-500">
            +{words.length - 8} more
          </span>
        ) : null}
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

type BrandVoiceCardProps = {
  voice: BrandVoiceOut | null;
};

export function BrandVoiceCard({ voice }: BrandVoiceCardProps) {
  // ── No voice data state ──
  if (!voice) {
    return (
      <section
        id="brand-voice-card"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"
      >
        <h2 className="text-lg font-semibold text-white">Brand Voice</h2>

        <div className="mt-4 space-y-4">
          <MaturityBadge sampleCount={0} />
          <TrainingCallToAction />
        </div>
      </section>
    );
  }

  // ── Voice data exists ──
  const dominantTone = getDominantTone(voice.tone_map);
  const showTrainingCta = voice.sample_count < TRAINING_CTA.minScriptsForFull;

  return (
    <section
      id="brand-voice-card"
      className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"
    >
      <h2 className="text-lg font-semibold text-white">Brand Voice</h2>

      <div className="mt-4 space-y-5">
        {/* Maturity tier (Upgrade 5) */}
        <MaturityBadge sampleCount={voice.sample_count} />

        {/* Sample depth + dominant tone */}
        <div className="space-y-1">
          <p className="text-sm text-slate-200">
            <span className="font-medium text-white">
              {voice.sample_count}
            </span>{" "}
            scripts analyzed
          </p>
          {dominantTone ? (
            <p className="text-xs text-slate-400">
              Dominant tone:{" "}
              <span className="font-medium text-slate-200">
                {dominantTone}
              </span>
            </p>
          ) : null}
        </div>

        {/* Top patterns (Upgrade 4) */}
        <PatternPills vocabulary={voice.vocabulary} />

        {/* Vocabulary preview (Upgrade 7) */}
        <VocabularyPreview vocabulary={voice.vocabulary} />

        {/* Training CTA (Upgrade 3) */}
        {showTrainingCta ? <TrainingCallToAction /> : null}
      </div>
    </section>
  );
}
