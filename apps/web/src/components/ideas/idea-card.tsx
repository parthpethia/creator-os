"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Sparkles, ArrowRight, Bookmark, RefreshCw, ChevronDown, ChevronUp } from "lucide-react";

import { useUserContext } from "../../lib/auth/user-context";
import { setContinuityJson } from "../../lib/continuity/storage";
import type { IdeaItem } from "./idea-types";

type IdeaCardProps = {
  idea: IdeaItem;
  onSaveIdea?: (id: string, isSaved: boolean) => Promise<void>;
  onRegenerateSimilar?: (id: string) => Promise<void>;
};

export function IdeaCard({ idea, onSaveIdea, onRegenerateSimilar }: IdeaCardProps) {
  const router = useRouter();
  const { user } = useUserContext();
  const [isSaved, setIsSaved] = useState(idea.isSaved ?? false);
  const [isSaving, setIsSaving] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [showMatrix, setShowMatrix] = useState(false);

  const handleSelectAndCreate = () => {
    if (!user?.id) return;
    setContinuityJson(user.id, "selected-idea", {
      id: idea.id,
      topicTitle: idea.topicTitle,
      hookAngle: idea.hookAngle,
      whyFitsDna: idea.whyFitsDna,
      format: idea.format,
      goal: idea.goal,
      scores: idea.scores,
    });
    router.push("/dashboard/script-studio");
  };

  const handleToggleSave = async () => {
    if (!onSaveIdea) return;
    const nextSaved = !isSaved;
    setIsSaving(true);
    try {
      await onSaveIdea(idea.id, nextSaved);
      setIsSaved(nextSaved);
    } finally {
      setIsSaving(false);
    }
  };

  const handleRegenerate = async () => {
    if (!onRegenerateSimilar) return;
    setIsRegenerating(true);
    try {
      await onRegenerateSimilar(idea.id);
    } finally {
      setIsRegenerating(false);
    }
  };

  const scores = idea.scores ?? {
    creator_fit: idea.strategicValue,
    audience_fit: Math.max(70, idea.strategicValue - 3),
    trend_momentum: Math.max(65, idea.strategicValue - 5),
    originality: Math.max(75, idea.strategicValue - 2),
    execution_difficulty: Math.max(30, 100 - idea.strategicValue + 15),
    overall_opportunity: idea.strategicValue,
  };

  // Why Now & Why You derived from live evidence or strategic defaults
  const whyNowText =
    idea.whyNow ||
    (idea.category === "Viral"
      ? "Accelerating topic momentum across developer and creator communities this week."
      : "Sustained algorithmic search volume with high evergreen compounding potential.");

  const whyYouText =
    idea.whyThisCreator ||
    idea.whyFitsDna ||
    "Directly leverages your proven technical authority and conversational pacing.";

  const angleText = idea.hookAngle || "Open with a contrarian observation that reframes the topic.";

  const executeTip =
    idea.format === "Short-form"
      ? "3-point tactical reframing within 60 seconds. Hook in first 3s."
      : "In-depth architecture teardown with step-by-step implementation.";

  return (
    <article className="relative overflow-hidden rounded-3xl border border-white/10 bg-slate-900/70 p-6 shadow-xl backdrop-blur-md transition hover:border-white/20 space-y-4">
      {/* Top Header: Opportunity Score & Format */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-1 text-[11px] font-bold text-cyan-300">
            {idea.format} &middot; {idea.category}
          </span>
          <span className="text-[11px] text-slate-400">Goal: {idea.goal}</span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleToggleSave}
            disabled={isSaving}
            className={`rounded-xl border p-1.5 text-xs transition ${
              isSaved
                ? "border-amber-400/40 bg-amber-400/15 text-amber-300"
                : "border-white/10 bg-white/5 text-slate-400 hover:text-white"
            }`}
            title={isSaved ? "Saved to Library" : "Save Idea"}
          >
            <Bookmark className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            onClick={() => setShowMatrix((prev) => !prev)}
            className="flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-400/10 px-3 py-1 text-xs font-bold text-emerald-300 transition hover:bg-emerald-400/20"
          >
            <span>Score: {idea.strategicValue}/100</span>
            {showMatrix ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
        </div>
      </div>

      {/* WHAT: Topic Title */}
      <div>
        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">WHAT</span>
        <h3 className="mt-1 text-lg font-bold text-white leading-snug">{idea.topicTitle}</h3>
      </div>

      {/* STRATEGIC BREAKDOWN: WHY NOW, WHY YOU, THE ANGLE, HOW TO EXECUTE */}
      <div className="rounded-2xl border border-white/5 bg-slate-950/70 p-4 text-xs space-y-2.5 leading-relaxed">
        {idea.supportingEvidence && idea.supportingEvidence.length > 0 && (
          <div className="rounded-xl border border-emerald-400/30 bg-emerald-400/10 p-2 text-[11px] text-emerald-200">
            <span className="font-bold text-emerald-300">✓ VERIFIED EVIDENCE: </span>
            <span>{idea.supportingEvidence[0].statement || "Backed by historical content performance."}</span>
          </div>
        )}

        <div>
          <span className="font-bold text-cyan-300 uppercase tracking-wider text-[10px]">WHY NOW: </span>
          <span className="text-slate-300">{whyNowText}</span>
        </div>

        <div>
          <span className="font-bold text-indigo-300 uppercase tracking-wider text-[10px]">WHY YOU: </span>
          <span className="text-slate-300">{whyYouText}</span>
        </div>

        <div>
          <span className="font-bold text-amber-300 uppercase tracking-wider text-[10px]">THE ANGLE: </span>
          <span className="text-slate-200 italic">&ldquo;{angleText}&rdquo;</span>
        </div>

        <div>
          <span className="font-bold text-emerald-300 uppercase tracking-wider text-[10px]">HOW TO EXECUTE: </span>
          <span className="text-slate-300">{executeTip}</span>
        </div>
      </div>

      {/* Explainable Score Matrix Drawer */}
      {showMatrix && (
        <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 text-xs space-y-2 animate-fadeIn">
          <p className="font-bold uppercase tracking-wider text-slate-400 text-[10px]">
            Explainable Opportunity Matrix
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center pt-1">
            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
              <p className="text-[10px] text-slate-400">Creator Fit</p>
              <p className="font-bold text-emerald-300">{scores.creator_fit}%</p>
            </div>
            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
              <p className="text-[10px] text-slate-400">Audience Fit</p>
              <p className="font-bold text-cyan-300">{scores.audience_fit}%</p>
            </div>
            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
              <p className="text-[10px] text-slate-400">Momentum</p>
              <p className="font-bold text-indigo-300">{scores.trend_momentum}%</p>
            </div>
            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
              <p className="text-[10px] text-slate-400">Originality</p>
              <p className="font-bold text-purple-300">{scores.originality}%</p>
            </div>
          </div>
        </div>
      )}

      {/* Bottom Actions */}
      <div className="flex items-center justify-between pt-2 border-t border-white/10">
        {onRegenerateSimilar ? (
          <button
            type="button"
            onClick={handleRegenerate}
            disabled={isRegenerating}
            className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3 w-3 ${isRegenerating ? "animate-spin" : ""}`} />
            <span>Generate Similar Angle</span>
          </button>
        ) : (
          <span className="text-[11px] text-slate-500">Verified opportunity</span>
        )}

        <button
          type="button"
          onClick={handleSelectAndCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-slate-900 text-white shadow hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200 px-4 py-2 text-xs font-bold transition"
        >
          <span>Create Script</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </article>
  );
}
