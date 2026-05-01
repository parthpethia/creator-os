"use client";

import Link from "next/link";

import { useUserContext } from "../../lib/auth/user-context";
import { setContinuityJson } from "../../lib/continuity/storage";
import type { IdeaItem } from "./idea-types";

type IdeaCardProps = {
  idea: IdeaItem;
};

export function IdeaCard({ idea }: IdeaCardProps) {
  const { user } = useUserContext();

  const handleSelectIdea = () => {
    if (!user?.id) return;
    setContinuityJson(user.id, "selected-idea", idea);
  };

  return (
    <article className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-base font-semibold text-white">{idea.topicTitle}</h3>
        <span className="rounded-full border border-emerald-300/30 bg-emerald-400/10 px-2.5 py-1 text-xs font-medium text-emerald-100">
          {idea.strategicValue}
        </span>
      </div>

      <p className="mt-3 text-sm text-slate-200">
        <span className="font-medium text-cyan-200">Hook angle: </span>
        {idea.hookAngle}
      </p>
      <p className="mt-2 text-sm text-slate-300">
        <span className="font-medium text-slate-200">Why it fits your DNA: </span>
        {idea.whyFitsDna}
      </p>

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
          className="rounded-xl border border-white/20 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-100 transition hover:bg-white/10"
        >
          Save Idea
        </button>
        <button
          type="button"
          className="rounded-xl border border-white/20 bg-white/5 px-3 py-2 text-xs font-semibold text-slate-100 transition hover:bg-white/10"
        >
          Regenerate Similar
        </button>
      </div>
    </article>
  );
}
