"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { IdeaCard } from "../../../components/ideas/idea-card";
import { IdeaFilters } from "../../../components/ideas/idea-filters";
import type { IdeaCategory, IdeaFormat, IdeaGoal, IdeaItem } from "../../../components/ideas/idea-types";

const DNA_READY_KEY = "creatoros-dna-ready";
const UPLOAD_KEY = "creatoros-upload-onboarding";

type UploadState = {
  contentStyle?: "short-form" | "long-form" | "mixed";
};

const mockIdeas: IdeaItem[] = [
  {
    id: "1",
    topicTitle: "The 20-Minute Productivity Reset for Burned-Out Creators",
    hookAngle: "Most creators do more but finish less because their day starts wrong.",
    whyFitsDna: "Matches your educational authority with practical frameworks.",
    format: "Short-form",
    category: "Viral",
    goal: "Growth",
    strategicValue: 94,
  },
  {
    id: "2",
    topicTitle: "How to Build a Content System That Survives Low-Motivation Days",
    hookAngle: "Discipline fails when the system is fragile.",
    whyFitsDna: "Uses your clear explanatory pacing and tactical closings.",
    format: "Long-form",
    category: "Evergreen",
    goal: "Authority",
    strategicValue: 91,
  },
  {
    id: "3",
    topicTitle: "3 Mistakes Smart Creators Make With Their Weekly Planning",
    hookAngle: "High performers often lose momentum through invisible planning errors.",
    whyFitsDna: "Plays to your analytical tone and corrective teaching style.",
    format: "Carousel",
    category: "Authority",
    goal: "Engagement",
    strategicValue: 88,
  },
  {
    id: "4",
    topicTitle: "The Creator Scorecard: Track What Actually Moves Revenue",
    hookAngle: "Vanity metrics are killing strategic decision making.",
    whyFitsDna: "Aligns with your audience's demand for practical leverage.",
    format: "Thread",
    category: "Authority",
    goal: "Authority",
    strategicValue: 90,
  },
  {
    id: "5",
    topicTitle: "Why Most Content Advice Fails in Real Creator Workflows",
    hookAngle: "Generic tactics break when context and constraints are ignored.",
    whyFitsDna: "Mirrors your contrarian openings and high-trust reasoning.",
    format: "Short-form",
    category: "Viral",
    goal: "Growth",
    strategicValue: 89,
  },
  {
    id: "6",
    topicTitle: "From Idea to Publish in 48 Hours: A Creator Sprint Method",
    hookAngle: "Speed is a competitive moat when quality is systemized.",
    whyFitsDna: "Strong fit for your execution-first audience positioning.",
    format: "Long-form",
    category: "Evergreen",
    goal: "Engagement",
    strategicValue: 86,
  },
  {
    id: "7",
    topicTitle: "A Better Way to Recycle Old Content Without Repeating Yourself",
    hookAngle: "Repurposing fails when creators copy format instead of insight.",
    whyFitsDna: "Builds on your framework-driven authority style.",
    format: "Carousel",
    category: "Community",
    goal: "Engagement",
    strategicValue: 84,
  },
  {
    id: "8",
    topicTitle: "The Creator Decision Tree: What to Post When You Are Stuck",
    hookAngle: "Decision fatigue is the hidden cost of creator consistency.",
    whyFitsDna: "Uses your strength in simplifying complexity fast.",
    format: "Thread",
    category: "Evergreen",
    goal: "Growth",
    strategicValue: 85,
  },
  {
    id: "9",
    topicTitle: "Build Authority Without Sounding Pretentious",
    hookAngle: "Authority comes from precision, not noise.",
    whyFitsDna: "Perfect for your direct teaching tone and tactical CTA style.",
    format: "Short-form",
    category: "Authority",
    goal: "Authority",
    strategicValue: 87,
  },
  {
    id: "10",
    topicTitle: "The Weekly Debrief Ritual Top Creators Use to Improve Retention",
    hookAngle: "Most creators publish and forget, then wonder why growth stalls.",
    whyFitsDna: "Aligns with your strategic post-content analysis perspective.",
    format: "Long-form",
    category: "Evergreen",
    goal: "Engagement",
    strategicValue: 83,
  },
  {
    id: "11",
    topicTitle: "5 Audience Questions That Should Drive Your Next Month of Content",
    hookAngle: "Your best strategy is hidden in recurring audience friction.",
    whyFitsDna: "Matches your clarity-first and audience-centric approach.",
    format: "Carousel",
    category: "Community",
    goal: "Growth",
    strategicValue: 82,
  },
  {
    id: "12",
    topicTitle: "What to Delete From Your Content Process This Week",
    hookAngle: "Optimization starts by removing low-leverage habits.",
    whyFitsDna: "Reinforces your decisive, practical creator guidance style.",
    format: "Thread",
    category: "Viral",
    goal: "Authority",
    strategicValue: 81,
  },
];

export default function IdeaLabPage() {
  const router = useRouter();
  const [ready, setReady] = useState<boolean | null>(null);
  const [contentStyle, setContentStyle] = useState<string>("mixed");
  const [formatFilter, setFormatFilter] = useState<IdeaFormat | "All">("All");
  const [categoryFilter, setCategoryFilter] = useState<IdeaCategory | "All">("All");
  const [goalFilter, setGoalFilter] = useState<IdeaGoal | "All">("All");

  useEffect(() => {
    const dnaReady = window.localStorage.getItem(DNA_READY_KEY) === "true";
    setReady(dnaReady);

    const rawUpload = window.localStorage.getItem(UPLOAD_KEY);
    if (rawUpload) {
      try {
        const parsed = JSON.parse(rawUpload) as UploadState;
        if (parsed.contentStyle) {
          setContentStyle(parsed.contentStyle);
        }
      } catch {
        // Keep fallback content style.
      }
    }
  }, []);

  useEffect(() => {
    if (ready === false) {
      const timer = window.setTimeout(() => {
        router.replace("/dashboard/creator-dna");
      }, 900);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [ready, router]);

  const filteredIdeas = useMemo(
    () =>
      mockIdeas.filter((idea) => {
        const formatMatch = formatFilter === "All" || idea.format === formatFilter;
        const categoryMatch = categoryFilter === "All" || idea.category === categoryFilter;
        const goalMatch = goalFilter === "All" || idea.goal === goalFilter;
        return formatMatch && categoryMatch && goalMatch;
      }),
    [formatFilter, categoryFilter, goalFilter],
  );

  const featuredIdea = useMemo(
    () => filteredIdeas.slice().sort((a, b) => b.strategicValue - a.strategicValue)[0],
    [filteredIdeas],
  );

  if (ready === null) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Loading Idea Lab intelligence...</p>
      </section>
    );
  }

  if (!ready) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Preparing your Idea Lab...</h1>
        <p className="mt-3 text-sm text-slate-300 md:text-base">
          Creator DNA is required before idea recommendations. Redirecting you now.
        </p>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Idea Intelligence</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Idea Lab</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          Strategic content opportunities designed for your voice, audience, and growth.
        </p>
        <p className="mt-4 text-sm text-cyan-200">
          Personalized context: your content style preference is <span className="font-semibold capitalize">{contentStyle}</span>.
        </p>
      </section>

      {featuredIdea ? (
        <section className="rounded-2xl border border-cyan-300/25 bg-cyan-400/10 p-5 md:p-6">
          <p className="text-xs uppercase tracking-[0.14em] text-cyan-100">Best Next Move</p>
          <h2 className="mt-2 text-xl font-semibold text-white md:text-2xl">{featuredIdea.topicTitle}</h2>
          <p className="mt-2 text-sm text-slate-100">
            <span className="font-semibold">Hook angle: </span>
            {featuredIdea.hookAngle}
          </p>
          <p className="mt-2 text-sm text-slate-100">
            <span className="font-semibold">Why now: </span>
            Highest strategic value in the current filter context.
          </p>
          <div className="mt-4">
            <Link
              href="/dashboard/script-studio"
              className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
            >
              Generate Script from This Idea
            </Link>
          </div>
        </section>
      ) : null}

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <p className="text-sm font-semibold text-white">Content Strategy Insight</p>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          You perform best when combining authority + actionable curiosity.
        </p>
      </section>

      <IdeaFilters
        format={formatFilter}
        category={categoryFilter}
        goal={goalFilter}
        onFormatChange={setFormatFilter}
        onCategoryChange={setCategoryFilter}
        onGoalChange={setGoalFilter}
      />

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold text-white">Personalized Idea Feed</h2>
          <p className="text-sm text-slate-400">{filteredIdeas.length} opportunities</p>
        </div>
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          {filteredIdeas.map((idea) => (
            <IdeaCard key={idea.id} idea={idea} />
          ))}
        </div>
      </section>
    </div>
  );
}
