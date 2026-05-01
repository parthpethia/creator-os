import Link from "next/link";

import type { GeneratedScriptOut } from "../../lib/api/types";
import {
  AUDIENCE_CTA,
  clampAudienceConfidence,
  getAudienceConfidenceColor,
  getCtaPsychologyLabel,
  getSophisticationDisplay,
  isAudienceInsufficient,
} from "../../lib/audience/audience-display";

// ---------------------------------------------------------------------------
// Mini confidence indicator
// ---------------------------------------------------------------------------

function MiniConfidence({ value }: { value: number }) {
  const clamped = clampAudienceConfidence(value);
  const color = getAudienceConfidenceColor(clamped);

  const barColor =
    color === "emerald"
      ? "bg-emerald-400"
      : color === "amber"
        ? "bg-amber-400"
        : "bg-slate-500";

  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/10">
        <div
          className={`h-full rounded-full ${barColor} transition-all duration-700`}
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span className="text-xs font-medium text-slate-300">{clamped}%</span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

type AudienceResonancePanelProps = {
  script: GeneratedScriptOut | null;
};

export function AudienceResonancePanel({
  script,
}: AudienceResonancePanelProps) {
  if (!script) return null;

  const hasAudience =
    script.audience_confidence > 0 || script.audience_sophistication;

  // ── No audience data state ──
  if (!hasAudience) {
    return (
      <section
        id="audience-resonance-panel"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"
      >
        <p className="text-sm font-semibold text-white">Audience Resonance</p>

        <div className="mt-4 space-y-3">
          <div className="rounded-xl border border-dashed border-white/10 bg-white/[0.02] px-4 py-3">
            <p className="text-xs text-slate-500">
              Analyze your audience to see resonance predictions for each
              script.
            </p>
          </div>
          <Link
            href={AUDIENCE_CTA.href}
            className="group flex items-center justify-between rounded-xl border border-violet-400/20 bg-gradient-to-r from-violet-500/8 to-cyan-500/8 px-3 py-2.5 transition hover:border-violet-400/30"
          >
            <div>
              <p className="text-xs font-semibold text-white">
                {AUDIENCE_CTA.headline}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Run DNA analysis to unlock
              </p>
            </div>
            <span className="text-sm text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-white">
              →
            </span>
          </Link>
        </div>
      </section>
    );
  }

  // ── Insufficient confidence state ──
  if (isAudienceInsufficient(script.audience_confidence)) {
    return (
      <section
        id="audience-resonance-panel"
        className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"
      >
        <p className="text-sm font-semibold text-white">Audience Resonance</p>

        <div className="mt-4 space-y-3">
          <MiniConfidence value={script.audience_confidence} />
          <div className="rounded-xl border border-amber-400/15 bg-amber-400/5 px-3 py-2.5">
            <p className="text-xs leading-relaxed text-amber-200/70">
              Low confidence — upload more scripts for reliable audience
              predictions.
            </p>
          </div>
        </div>
      </section>
    );
  }

  // ── Active resonance state ──
  const sophistication = getSophisticationDisplay(
    script.audience_sophistication,
  );

  const sophisticationColorMap = {
    cyan: "border-cyan-400/30 bg-cyan-400/10 text-cyan-200",
    amber: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    emerald: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
  };

  return (
    <section
      id="audience-resonance-panel"
      className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"
    >
      <p className="text-sm font-semibold text-white">Audience Resonance</p>

      <div className="mt-4 space-y-4">
        {/* Confidence bar */}
        <div className="space-y-1.5">
          <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
            Resonance Confidence
          </p>
          <MiniConfidence value={script.audience_confidence} />
        </div>

        {/* "This script is optimized for..." */}
        <div className="rounded-xl border border-violet-400/15 bg-violet-400/5 px-3.5 py-2.5">
          <p className="text-xs text-slate-400">This script is optimized for</p>
          <p className="mt-1 text-sm font-medium text-white">
            {sophistication.label}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-400">
            {sophistication.description}
          </p>
        </div>

        {/* Sophistication badge */}
        <div className="space-y-1.5">
          <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
            Audience Level
          </p>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${sophisticationColorMap[sophistication.color]}`}
          >
            <span
              className={`inline-block h-1.5 w-1.5 rounded-full ${
                sophistication.color === "cyan"
                  ? "bg-cyan-400"
                  : sophistication.color === "amber"
                    ? "bg-amber-400"
                    : "bg-emerald-400"
              }`}
            />
            {sophistication.label}
          </span>
        </div>

        {/* Resonance themes */}
        {script.audience_resonance_themes.length > 0 ? (
          <div className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
              Resonance Themes
            </p>
            <div className="flex flex-wrap gap-1.5">
              {script.audience_resonance_themes.map((theme) => (
                <span
                  key={theme}
                  className="rounded-md border border-cyan-400/20 bg-cyan-400/8 px-2 py-0.5 text-xs text-cyan-200"
                >
                  {theme}
                </span>
              ))}
            </div>
          </div>
        ) : null}

        {/* CTA recommendation */}
        {script.audience_cta_recommendation ? (
          <div className="space-y-1.5">
            <p className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">
              CTA Strategy
            </p>
            <p className="text-xs leading-relaxed text-slate-300">
              {script.audience_cta_recommendation}
            </p>
          </div>
        ) : null}
      </div>
    </section>
  );
}
