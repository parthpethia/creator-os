"use client";

import React from "react";
import Link from "next/link";
import { Sparkles, ArrowRight, Lightbulb, TrendingUp, CheckCircle2 } from "lucide-react";

export type CreatorOSInsight = {
  id?: string;
  observation: string;
  evidence: string;
  interpretation: string;
  recommendation: string;
  actionLabel?: string;
  actionHref?: string;
  onActionClick?: () => void;
  tag?: string;
};

type InsightCardProps = {
  insight: CreatorOSInsight;
  className?: string;
};

export function InsightCard({ insight, className = "" }: InsightCardProps) {
  return (
    <article
      className={`relative overflow-hidden rounded-2xl border border-indigo-500/30 bg-gradient-to-br from-indigo-950/40 via-slate-900/60 to-purple-950/20 p-6 shadow-xl backdrop-blur-md transition-all hover:border-indigo-500/50 ${className}`}
    >
      {/* Glow effect accent */}
      <div className="pointer-events-none absolute -right-12 -top-12 h-32 w-32 rounded-full bg-indigo-500/15 blur-2xl" />

      {/* Header with Distinctive Branding */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-indigo-400/30 bg-indigo-500/20 text-indigo-300">
            <Sparkles className="h-4 w-4 text-cyan-300" />
          </div>
          <div>
            <span className="text-[11px] font-bold uppercase tracking-[0.16em] text-cyan-300">
              CreatorOS Insight
            </span>
            <p className="text-xs text-slate-400">Continuous Strategic Intelligence</p>
          </div>
        </div>

        {insight.tag && (
          <span className="rounded-full border border-indigo-400/30 bg-indigo-500/10 px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-200">
            {insight.tag}
          </span>
        )}
      </div>

      {/* Observation (Hero statement) */}
      <div className="mt-4">
        <h4 className="text-base font-semibold leading-snug text-white">
          {insight.observation}
        </h4>
      </div>

      {/* Evidence, Interpretation & Recommendation Grid */}
      <div className="mt-4 space-y-2.5 rounded-xl border border-white/5 bg-slate-950/50 p-4 text-xs">
        <div className="flex items-start gap-2.5 text-slate-300">
          <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
          <div>
            <span className="font-semibold text-slate-200">Evidence: </span>
            <span className="text-slate-300">{insight.evidence}</span>
          </div>
        </div>

        <div className="flex items-start gap-2.5 text-slate-300">
          <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
          <div>
            <span className="font-semibold text-slate-200">Interpretation: </span>
            <span className="text-slate-300">{insight.interpretation}</span>
          </div>
        </div>

        <div className="flex items-start gap-2.5 text-slate-300">
          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan-400" />
          <div>
            <span className="font-semibold text-cyan-200">Recommendation: </span>
            <span className="text-slate-200">{insight.recommendation}</span>
          </div>
        </div>
      </div>

      {/* Action CTA */}
      <div className="mt-4 flex items-center justify-between pt-1">
        <span className="text-[11px] text-slate-400">Verified by performance feedback loop</span>

        {insight.actionHref ? (
          <Link
            href={insight.actionHref}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-950 shadow transition hover:bg-slate-200"
          >
            <span>{insight.actionLabel || "Use This Pattern"}</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        ) : (
          <button
            type="button"
            onClick={insight.onActionClick}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-950 shadow transition hover:bg-slate-200"
          >
            <span>{insight.actionLabel || "Use This Pattern"}</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        )}
      </div>
    </article>
  );
}
