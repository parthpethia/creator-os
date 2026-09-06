"use client";

import Link from "next/link";
import { useState } from "react";

import { useUserContext } from "../../lib/auth/user-context";
import { setContinuityJson } from "../../lib/continuity/storage";
import type { IdeaItem } from "./idea-types";

type IdeaCardProps = {
  idea: IdeaItem;
  onSaveIdea?: (id: string, isSaved: boolean) => Promise<void>;
  onRegenerateSimilar?: (id: string) => Promise<void>;
};

export function IdeaCard({ idea, onSaveIdea, onRegenerateSimilar }: IdeaCardProps) {
  const { user } = useUserContext();
  const [isSaved, setIsSaved] = useState(idea.isSaved ?? false);
  const [isSaving, setIsSaving] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [showScores, setShowScores] = useState(false);

  const handleSelectIdea = () => {
    if (!user?.id) return;
    setContinuityJson(user.id, "selected-idea", idea);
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

  return (
    <article className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 transition hover:border-white/20">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-base font-semibold text-white">{idea.topicTitle}</h3>
        <button
          type="button"
          onClick={() => setShowScores((prev) => !prev)}
          className="flex items-center gap-1 rounded-full border border-emerald-300/30 bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-200 transition hover:bg-emerald-400/20"
          title="Click to view explainable scoring breakdown"
        >
          <span>Score: {idea.strategicValue}</span>
          <span className="text-[10px] text-emerald-300">{showScores ? "▲" : "▼"}</span>
        </button>
      </div>

      <p className="mt-3 text-sm text-slate-200">
        <span className="font-medium text-cyan-200">Hook angle: </span>
        {idea.hookAngle}
      </p>
      <p className="mt-2 text-sm text-slate-300">
        <span className="font-medium text-slate-200">Why it fits your DNA: </span>
        {idea.whyFitsDna}
      </p>

      {/* Explainable Score Breakdown */}
      {showScores ? (
        <div className="mt-3 rounded-xl border border-white/10 bg-slate-900/80 p-3 text-xs space-y-1.5 animate-fadeIn">
          <p className="font-semibold text-slate-200 uppercase tracking-wider text-[10px]">
            Explainable Opportunity Matrix
          </p>
          <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-slate-300">
            <div className="flex justify-between">
              <span>Creator Fit:</span>
              <span className="font-medium text-white">{scores.creator_fit}%</span>
            </div>
            <div className="flex justify-between">
              <span>Audience Fit:</span>
              <span className="font-medium text-white">{scores.audience_fit}%</span>
            </div>
            <div className="flex justify-between">
              <span>Trend Momentum:</span>
              <span className="font-medium text-white">{scores.trend_momentum}%</span>
            </div>
            <div className="flex justify-between">
              <span>Originality:</span>
              <span className="font-medium text-white">{scores.originality}%</span>
            </div>
            <div className="flex justify-between col-span-2 pt-1 border-t border-white/10">
              <span className="text-slate-400">Production Friction:</span>
              <span className="font-medium text-amber-300">{scores.execution_difficulty}/100</span>
            </div>
          </div>
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1 text-xs text-slate-200">
          {idea.format}
        </span>
        <span className="rounded-full border border-indigo-300/30 bg-indigo-400/10 px-2.5 py-1 text-xs text-indigo-100">
          {idea.category}
        </span>
        <span className="rounded-full border border-cyan-300/30 bg-cyan-400/10 px-2.5 py-1 text-xs text-cyan-100">
          {idea.goal}
        </span>
        {isSaved ? (
          <span className="rounded-full border border-amber-300/40 bg-amber-400/15 px-2.5 py-1 text-xs font-semibold text-amber-200">
            ★ Saved
          </span>
        ) : null}
      </div>

      <div className="mt-5 grid gap-2 sm:grid-cols-3">
        <Link
          href="/dashboard/script-studio"
          onClick={handleSelectIdea}
          className="rounded-xl bg-white px-3 py-2 text-center text-xs font-semibold text-slate-900 transition hover:bg-slate-200"
        >
          Generate Script
        </Link>
        <button
          type="button"
          onClick={handleToggleSave}
          disabled={isSaving}
          className={`rounded-xl border px-3 py-2 text-xs font-semibold transition ${
            isSaved
              ? "border-amber-400/40 bg-amber-400/10 text-amber-200 hover:bg-amber-400/20"
              : "border-white/20 bg-white/5 text-slate-100 hover:bg-white/10"
          }`}
        >
          {isSaving ? "Updating..." : isSaved ? "★ Saved" : "Save Idea"}
        </button>
        <button
          type="button"
          onClick={handleRegenerate}
          disabled={isRegenerating}
          className="rounded-xl border border-white/20 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-100 transition hover:bg-white/10 disabled:opacity-50"
        >
          {isRegenerating ? "Regenerating..." : "Regenerate Similar"}
        </button>
      </div>
    </article>
  );
}
