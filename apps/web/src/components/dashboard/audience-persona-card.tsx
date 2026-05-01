"use client";

import Link from "next/link";

import type { AudiencePersonaOut } from "../../lib/api/types";
import {
  AUDIENCE_CTA,
  clampAudienceConfidence,
  getAudienceConfidenceColor,
  getCtaPsychologyLabel,
  getDriverEmoji,
  getSophisticationDisplay,
  isAudienceInsufficient,
} from "../../lib/audience/audience-display";

// ---------------------------------------------------------------------------
// Confidence gauge (reuses visual pattern from voice-intelligence-panel)
// ---------------------------------------------------------------------------

function AudienceConfidenceGauge({ value }: { value: number }) {
  const clamped = clampAudienceConfidence(value);
  const color = getAudienceConfidenceColor(clamped);
  const radius = 32;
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
    <div
      className="relative flex items-center justify-center"
      style={{ width: 80, height: 80 }}
    >
      <svg width="80" height="80" viewBox="0 0 80 80" className="-rotate-90">
        <circle
          cx="40"
          cy="40"
          r={radius}
          fill="none"
          stroke="rgba(148,163,184,0.12)"
          strokeWidth="5"
        />
        <circle
          cx="40"
          cy="40"
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth="5"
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
        <span className="text-lg font-bold text-white">{clamped}%</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Sophistication badge
// ---------------------------------------------------------------------------

function SophisticationBadge({ level }: { level: string }) {
  const display = getSophisticationDisplay(level);

  const colorMap = {
    cyan: "border-cyan-400/30 bg-cyan-400/10 text-cyan-200",
    amber: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    emerald: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
  };

  const dotMap = {
    cyan: "bg-cyan-400",
    amber: "bg-amber-400",
    emerald: "bg-emerald-400",
  };

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Audience Sophistication
      </p>
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${colorMap[display.color]}`}
      >
        <span
          className={`inline-block h-1.5 w-1.5 rounded-full ${dotMap[display.color]}`}
        />
        {display.label}
      </span>
      <p className="text-xs text-slate-400">{display.description}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Emotional driver pills
// ---------------------------------------------------------------------------

function EmotionalDrivers({ drivers }: { drivers: string[] }) {
  if (!drivers.length) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Emotional Drivers
      </p>
      <div className="flex flex-wrap gap-2">
        {drivers.slice(0, 3).map((driver) => (
          <span
            key={driver}
            className="rounded-lg border border-violet-400/25 bg-violet-400/10 px-2.5 py-1 text-xs font-medium text-violet-200"
          >
            {getDriverEmoji(driver)} {driver}
          </span>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Pain points list
// ---------------------------------------------------------------------------

function PainPointsList({ painPoints }: { painPoints: string[] }) {
  if (!painPoints.length) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Audience Pain Points
      </p>
      <ul className="space-y-1.5">
        {painPoints.slice(0, 3).map((point) => (
          <li
            key={point}
            className="flex items-start gap-2 text-xs text-slate-300"
          >
            <span className="mt-0.5 text-rose-400">•</span>
            {point}
          </li>
        ))}
        {painPoints.length > 3 ? (
          <li className="text-xs text-slate-500">
            +{painPoints.length - 3} more
          </li>
        ) : null}
      </ul>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Resonance themes
// ---------------------------------------------------------------------------

function ResonanceThemes({ themes }: { themes: string[] }) {
  if (!themes.length) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Content Resonance
      </p>
      <div className="flex flex-wrap gap-1.5">
        {themes.slice(0, 4).map((theme) => (
          <span
            key={theme}
            className="rounded-md border border-cyan-400/20 bg-cyan-400/8 px-2 py-0.5 text-xs text-cyan-200"
          >
            {theme}
          </span>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// CTA psychology badges
// ---------------------------------------------------------------------------

function CtaPsychologyBadges({
  ctaPsychology,
}: {
  ctaPsychology: Record<string, string>;
}) {
  const primary = ctaPsychology.primary;
  const secondary = ctaPsychology.secondary;

  if (!primary) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        CTA Psychology
      </p>
      <div className="flex flex-wrap gap-2">
        <span className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-200">
          {getCtaPsychologyLabel(primary)}
        </span>
        {secondary ? (
          <span className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-slate-300">
            {getCtaPsychologyLabel(secondary)}
          </span>
        ) : null}
      </div>
      {ctaPsychology.reasoning ? (
        <p className="text-xs text-slate-400">{ctaPsychology.reasoning}</p>
      ) : null}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Messaging recommendations
// ---------------------------------------------------------------------------

function MessagingRecommendations({ recs }: { recs: string[] }) {
  if (!recs.length) return null;

  return (
    <div className="space-y-2">
      <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
        Messaging Recommendations
      </p>
      <ul className="space-y-2">
        {recs.slice(0, 3).map((rec, i) => (
          <li
            key={rec}
            className="flex items-start gap-2 rounded-lg border border-white/5 bg-white/[0.02] px-3 py-2 text-xs leading-relaxed text-slate-300"
          >
            <span className="mt-0.5 font-semibold text-cyan-400">
              {i + 1}.
            </span>
            {rec}
          </li>
        ))}
      </ul>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Discover CTA
// ---------------------------------------------------------------------------

function DiscoverCta() {
  return (
    <Link
      href={AUDIENCE_CTA.href}
      className="group flex items-center justify-between rounded-xl border border-violet-400/20 bg-gradient-to-r from-violet-500/10 to-cyan-500/10 px-4 py-3.5 transition hover:border-violet-400/35 hover:from-violet-500/15 hover:to-cyan-500/15"
    >
      <div>
        <p className="text-sm font-semibold text-white">
          {AUDIENCE_CTA.headline}
        </p>
        <p className="mt-0.5 text-xs text-slate-300">
          {AUDIENCE_CTA.description}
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

type AudiencePersonaCardProps = {
  persona: AudiencePersonaOut | null;
};

export function AudiencePersonaCard({ persona }: AudiencePersonaCardProps) {
  // ── No persona data state ──
  if (!persona) {
    return (
      <section
        id="audience-persona-card"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"
      >
        <h2 className="text-lg font-semibold text-white">
          Audience Intelligence
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          CreatorOS hasn&apos;t analyzed your audience yet.
        </p>
        <div className="mt-4">
          <DiscoverCta />
        </div>
      </section>
    );
  }

  // ── Insufficient data state (confidence < 50%) ──
  if (isAudienceInsufficient(persona.confidence_score)) {
    return (
      <section
        id="audience-persona-card"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"
      >
        <h2 className="text-lg font-semibold text-white">
          Audience Intelligence
        </h2>

        <div className="mt-4 space-y-4">
          <div className="flex items-center gap-3">
            <AudienceConfidenceGauge value={persona.confidence_score} />
            <div>
              <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
                Insufficient Data
              </p>
              <p className="mt-1 text-sm text-slate-300">
                Confidence is too low to show a reliable persona.
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-amber-400/20 bg-amber-400/5 px-4 py-3">
            <p className="text-xs leading-relaxed text-amber-200/80">
              {AUDIENCE_CTA.insufficientDataMessage}
            </p>
          </div>

          <DiscoverCta />
        </div>
      </section>
    );
  }

  // ── Full persona state ──
  return (
    <section
      id="audience-persona-card"
      className="rounded-2xl border border-white/10 bg-white/[0.03] p-6"
    >
      <div className="flex items-start justify-between">
        <h2 className="text-lg font-semibold text-white">
          Audience Intelligence
        </h2>
        <span className="rounded-full border border-violet-400/30 bg-violet-400/10 px-2.5 py-0.5 text-xs font-medium text-violet-200">
          {clampAudienceConfidence(persona.confidence_score)}% confident
        </span>
      </div>

      <div className="mt-5 space-y-5">
        {/* Sophistication */}
        <SophisticationBadge level={persona.sophistication_level} />

        {/* Emotional drivers */}
        <EmotionalDrivers drivers={persona.emotional_drivers} />

        {/* Pain points */}
        <PainPointsList painPoints={persona.pain_points} />

        {/* Resonance themes */}
        <ResonanceThemes themes={persona.resonance_themes} />

        {/* CTA psychology */}
        <CtaPsychologyBadges ctaPsychology={persona.cta_psychology} />

        {/* Messaging recommendations */}
        <MessagingRecommendations recs={persona.messaging_recommendations} />

        {/* Aspiration themes footer */}
        {persona.aspiration_themes.length > 0 ? (
          <div className="space-y-1 border-t border-white/5 pt-3">
            <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
              Your Audience Aspires To
            </p>
            <div className="flex flex-wrap gap-1.5">
              {persona.aspiration_themes.slice(0, 3).map((theme) => (
                <span
                  key={theme}
                  className="rounded-md border border-white/8 bg-white/[0.04] px-2 py-0.5 text-xs text-slate-300"
                >
                  {theme}
                </span>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </section>
  );
}
