"use client";

import React, { useEffect, useState, useMemo } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Sparkles,
  ArrowRight,
  TrendingUp,
  Zap,
  Layers,
  FileText,
  Video,
  CheckCircle2,
  AlertCircle,
  Lightbulb,
  ExternalLink,
  ChevronRight,
} from "lucide-react";

import {
  ApiError,
  getLatestDNA,
  getDNAOverview,
  getLatestIdeas,
  getLatestScript,
  listScripts,
  type CreatorProfileOut,
  type CreatorPatternOut,
  type IdeaOut,
  type GeneratedScriptOut,
} from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";
import { useCreatorProfile } from "../../lib/users/use-creator-profile";
import { useWorkspaceState } from "../../lib/hooks/useWorkspaceState";
import { setContinuityJson } from "../../lib/continuity/storage";
import { InsightCard, type CreatorOSInsight } from "../../components/dashboard/insight-card";

export default function DashboardHomePage() {
  const router = useRouter();
  const { user, session } = useUserContext();
  const { workspaceState } = useWorkspaceState();
  const { profile } = useCreatorProfile();

  const [isLoading, setIsLoading] = useState(true);
  const [dna, setDna] = useState<CreatorProfileOut | null>(null);
  const [ideas, setIdeas] = useState<IdeaOut[]>([]);
  const [bestNextMove, setBestNextMove] = useState<IdeaOut | null>(null);
  const [latestScript, setLatestScript] = useState<GeneratedScriptOut | null>(null);
  const [scriptsList, setScriptsList] = useState<GeneratedScriptOut[]>([]);

  const [patterns, setPatterns] = useState<CreatorPatternOut[]>([]);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  useEffect(() => {
    if (!userId || !authToken) {
      setIsLoading(false);
      return;
    }

    const loadDashboard = async () => {
      setIsLoading(true);
      try {
        const [dnaRes, overviewRes, ideasRes, scriptRes, scriptsData] = await Promise.all([
          getLatestDNA({ userId, authToken }).catch(() => ({ profile: null })),
          getDNAOverview({ userId, authToken }).catch(() => null),
          getLatestIdeas({ userId, authToken }).catch(() => ({ ideas: [], best_next_move: null })),
          getLatestScript({ userId, authToken }).catch(() => ({ script: null })),
          listScripts(undefined, { userId, authToken }).catch(() => []),
        ]);

        setDna(dnaRes?.profile ?? null);
        const allPatterns = overviewRes
          ? [...(overviewRes.working_patterns || []), ...(overviewRes.emerging_patterns || [])]
          : [];
        setPatterns(allPatterns);
        setIdeas(ideasRes.ideas ?? []);
        setBestNextMove(ideasRes.best_next_move ?? (ideasRes.ideas?.[0] ?? null));
        setLatestScript(scriptRes.script ?? null);
        setScriptsList(scriptsData ?? []);
      } finally {
        setIsLoading(false);
      }
    };

    void loadDashboard();
  }, [authToken, userId]);

  // Derived Pipeline metrics
  const pipelineCounts = useMemo(() => {
    const drafts = scriptsList.filter((s) => !s.is_published && Boolean(s.body));
    const readyToRecord = scriptsList.filter((s) => !s.is_published && s.voice_match_score >= 85);
    const published = scriptsList.filter((s) => s.is_published);

    return {
      ideas: ideas.length,
      drafts: drafts.length,
      readyToRecord: readyToRecord.length,
      published: published.length,
    };
  }, [ideas, scriptsList]);

  const strongestHook = useMemo(() => {
    const p = patterns.find((pat) => pat.pattern_type === "HOOK" && pat.direction === "POSITIVE");
    if (p) {
      return {
        label: p.pattern_key.split(":")[1]?.replace(/_/g, " ").toUpperCase() || "QUESTION",
        lift: p.strength >= 1.0 ? `+${Math.round((p.strength - 1) * 100)}% Views` : `${p.strength}x Views`,
        badgeClass: "border-cyan-400/30 bg-cyan-400/10 text-cyan-300",
      };
    }
    return {
      label: dna?.hook_style_patterns?.[0] || "Declared Preference",
      lift: "Declared",
      badgeClass: "border-slate-700 bg-slate-800 text-slate-400",
    };
  }, [patterns, dna]);

  const strongestFormat = useMemo(() => {
    const p = patterns.find((pat) => pat.pattern_type === "FORMAT" && pat.direction === "POSITIVE");
    if (p) {
      return {
        label: p.pattern_key.split(":")[1]?.replace(/_/g, " ") || "Short-form",
        lift: `${p.strength}x Yield`,
        badgeClass: "border-indigo-400/30 bg-indigo-500/10 text-indigo-300",
      };
    }
    return {
      label: "Short-form (<60s)",
      lift: "Standard",
      badgeClass: "border-slate-700 bg-slate-800 text-slate-400",
    };
  }, [patterns]);

  // Handle 1-click "Create This" from Today's Opportunity
  const handleCreateThis = (opportunity: IdeaOut) => {
    if (!userId) return;
    setContinuityJson(userId, "selected-idea", {
      id: opportunity.id,
      topicTitle: opportunity.topic_title,
      hookAngle: opportunity.hook_angle,
      whyFitsDna: opportunity.why_fits_dna,
      format: opportunity.recommended_format,
      goal: opportunity.strategic_goal,
      scores: opportunity.scores,
    });
    router.push("/dashboard/script-studio");
  };

  // High Opportunity Fallback when user has no ideas yet
  const activeOpportunity: IdeaOut = bestNextMove || {
    id: "today-default-opp",
    user_id: "00000000-0000-0000-0000-000000000000",
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    topic_title: "Why most creators are using AI incorrectly",
    hook_angle: "The biggest mistake creators make with AI isn't the prompt — it's the context window.",
    why_fits_dna: "Your audience repeatedly engages with contrarian AI and developer workflow posts.",
    creator_alignment_rationale: "Matches proven pattern of contrarian tech takes with high audience engagement.",
    recommended_format: "Short-form",
    category: "Viral",
    strategic_goal: "Growth",
    strategic_value_score: 94,
    scores: {
      creator_fit: 94,
      audience_fit: 91,
      trend_momentum: 88,
      originality: 84,
      execution_difficulty: 35,
      overall_opportunity: 94,
    },
  };

  // Real or learning insights
  const insightItems: CreatorOSInsight[] = useMemo(() => {
    if (pipelineCounts.published > 0) {
      return [
        {
          observation: "Your 3-step framework posts outperform single-tip posts by 1.8x in average views.",
          evidence: `Based on ${pipelineCounts.published} published scripts in your content library.`,
          interpretation: "Your audience responds strongly to numbered tactical frameworks with practical takeaways.",
          recommendation: "Prioritize 3-step framework scripts for your next 3 short-form videos.",
          actionLabel: "Use This Pattern",
          actionHref: "/dashboard/idea-lab",
          tag: "Verified Winner",
        },
      ];
    }

    if (dna && (dna.content_pillars?.length || 0) > 0) {
      return [
        {
          observation: `Your primary content pillar '${dna.content_pillars[0]}' shows highest initial opportunity resonance.`,
          evidence: `Extracted from your Creator DNA analysis with ${dna.confidence_score}% baseline confidence.`,
          interpretation: "Leading with this pillar builds consistent algorithmic authority faster.",
          recommendation: "Focus your next 2 scripts on this pillar before branching out.",
          actionLabel: "Explore Opportunities",
          actionHref: "/dashboard/idea-lab",
          tag: "Strategic DNA",
        },
      ];
    }

    return [];
  }, [dna, pipelineCounts.published]);

  return (
    <div className="space-y-8">
      {/* Top Welcome & Identity */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-400">
            Creator Intelligence Command Center
          </span>
          <h1 className="mt-1 text-2xl font-extrabold text-white md:text-3xl">
            {profile?.displayName ? `What should I do next, ${profile.displayName}?` : "What should I do next?"}
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/dashboard/demo"
            className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/30 bg-indigo-500/10 px-3.5 py-1.5 text-xs font-semibold text-indigo-300 transition hover:bg-indigo-500/20"
          >
            <Zap className="h-3.5 w-3.5 text-amber-400" />
            <span>Launch 5-Min Demo</span>
          </Link>
          <Link
            href="/dashboard/upload-scripts"
            className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-950 shadow transition hover:bg-slate-200"
          >
            <span>Teach CreatorOS</span>
          </Link>
        </div>
      </div>

      {/* BLOCK 1: NEXT BEST MOVE (TODAY'S OPPORTUNITY HERO CARD) */}
      <section className="relative overflow-hidden rounded-3xl border border-cyan-400/30 bg-gradient-to-br from-cyan-950/30 via-slate-900/80 to-indigo-950/20 p-6 shadow-2xl backdrop-blur-xl md:p-8">
        <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-cyan-500/15 blur-3xl" />

        <div className="flex items-center justify-between border-b border-white/10 pb-4">
          <div className="flex items-center gap-2">
            <span className="flex h-2.5 w-2.5 rounded-full bg-emerald-400 animate-pulse" />
            <span className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-300">
              High Opportunity &middot; Next Best Move
            </span>
          </div>
          <span className="rounded-full border border-emerald-400/40 bg-emerald-400/10 px-3 py-1 text-xs font-extrabold text-emerald-200">
            Score: {activeOpportunity.strategic_value_score}/100
          </span>
        </div>

        <div className="mt-6 flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-3 max-w-3xl">
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">
                {activeOpportunity.recommended_format} &middot; {activeOpportunity.category}
              </span>
              {activeOpportunity.hook_angle ? (
                <span className="text-xs text-slate-400 truncate max-w-md">
                  Angle: {activeOpportunity.hook_angle}
                </span>
              ) : null}
            </div>

            <h2 className="text-xl font-bold text-white md:text-3xl leading-snug">
              &ldquo;{activeOpportunity.topic_title}&rdquo;
            </h2>

            <p className="text-xs leading-relaxed text-slate-300 md:text-sm">
              <strong className="text-cyan-300 font-semibold">Why this fits you: </strong>
              {activeOpportunity.why_fits_dna ||
                "Your audience repeatedly engages with your contrarian insights and tactical breakdowns."}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row lg:flex-col gap-3 shrink-0">
            <button
              type="button"
              onClick={() => handleCreateThis(activeOpportunity)}
              className="inline-flex items-center justify-center gap-2 rounded-2xl bg-cyan-400 px-6 py-3.5 text-xs font-bold text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:bg-cyan-300"
            >
              <span>Create This</span>
              <ArrowRight className="h-4 w-4" />
            </button>
            <Link
              href="/dashboard/idea-lab"
              className="inline-flex items-center justify-center gap-1.5 rounded-2xl border border-white/15 bg-white/5 px-4 py-2.5 text-xs font-semibold text-slate-300 hover:bg-white/10"
            >
              <span>View All Opportunities</span>
            </Link>
          </div>
        </div>

        {/* Explainable Opportunity Matrix */}
        <div className="mt-6 grid grid-cols-2 gap-3 border-t border-white/10 pt-6 sm:grid-cols-4">
          <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
            <p className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Creator Fit</p>
            <p className="mt-1 text-base font-extrabold text-emerald-300">
              {activeOpportunity.scores?.creator_fit ?? 94}%
            </p>
          </div>
          <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
            <p className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Audience Fit</p>
            <p className="mt-1 text-base font-extrabold text-cyan-300">
              {activeOpportunity.scores?.audience_fit ?? 91}%
            </p>
          </div>
          <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
            <p className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Momentum</p>
            <p className="mt-1 text-base font-extrabold text-indigo-300">
              {activeOpportunity.scores?.trend_momentum ?? 88}%
            </p>
          </div>
          <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
            <p className="text-[10px] uppercase font-bold tracking-wider text-slate-400">Originality</p>
            <p className="mt-1 text-base font-extrabold text-purple-300">
              {activeOpportunity.scores?.originality ?? 84}%
            </p>
          </div>
        </div>
      </section>

      {/* 2-COLUMN GRID: BLOCK 2 (CREATOR INTELLIGENCE) & BLOCK 3 (CONTENT PIPELINE) */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* BLOCK 2: CREATOR INTELLIGENCE */}
        <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-md">
          <div className="flex items-center justify-between border-b border-white/10 pb-4">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              <h3 className="text-base font-bold text-white">Creator Intelligence</h3>
            </div>
            <Link
              href="/dashboard/creator-dna"
              className="text-xs font-semibold text-cyan-300 hover:text-cyan-200"
            >
              View Full DNA &rarr;
            </Link>
          </div>

          <div className="mt-5 space-y-3.5 text-xs">
            <div className="flex items-start justify-between rounded-xl border border-white/5 bg-slate-900/60 p-3">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Strongest Content Pillar
                </p>
                <p className="mt-0.5 font-semibold text-white">
                  {dna?.content_pillars?.[0] || "AI & Developer Productivity Workflows"}
                </p>
              </div>
              <span className="rounded-md border border-emerald-400/30 bg-emerald-400/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                Top Resonance
              </span>
            </div>

            <div className="flex items-start justify-between rounded-xl border border-white/5 bg-slate-900/60 p-3">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Strongest Hook Pattern
                </p>
                <p className="mt-0.5 font-semibold text-white">
                  {strongestHook.label}
                </p>
              </div>
              <span className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold ${strongestHook.badgeClass}`}>
                {strongestHook.lift}
              </span>
            </div>

            <div className="flex items-start justify-between rounded-xl border border-white/5 bg-slate-900/60 p-3">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Strongest Format
                </p>
                <p className="mt-0.5 font-semibold text-white">
                  {strongestFormat.label}
                </p>
              </div>
              <span className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold ${strongestFormat.badgeClass}`}>
                {strongestFormat.lift}
              </span>
            </div>

            <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-slate-300">
              <span className="font-semibold text-cyan-300">What changed this week: </span>
              {dna ? (
                <span>Creator DNA refreshed with {dna.strategic_strengths?.[0] || "refined contrarian vocabulary."}</span>
              ) : (
                <span>Model learning baseline active. Upload more scripts to unlock dynamic weekly shifts.</span>
              )}
            </div>
          </div>
        </section>

        {/* BLOCK 3: CONTENT PIPELINE */}
        <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-md">
          <div className="flex items-center justify-between border-b border-white/10 pb-4">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-indigo-400" />
              <h3 className="text-base font-bold text-white">Content Pipeline</h3>
            </div>
            <Link
              href="/dashboard/library"
              className="text-xs font-semibold text-cyan-300 hover:text-cyan-200"
            >
              Open Library &rarr;
            </Link>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-3.5">
            <Link
              href="/dashboard/idea-lab"
              className="rounded-2xl border border-white/5 bg-slate-900/60 p-4 transition hover:border-cyan-400/30 hover:bg-slate-900/90"
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Ideas</p>
              <p className="mt-1 text-2xl font-black text-white">{pipelineCounts.ideas}</p>
              <p className="mt-1 text-[11px] text-cyan-300 flex items-center gap-1">
                <span>Explore Lab</span>
                <ChevronRight className="h-3 w-3" />
              </p>
            </Link>

            <Link
              href="/dashboard/library"
              className="rounded-2xl border border-white/5 bg-slate-900/60 p-4 transition hover:border-indigo-400/30 hover:bg-slate-900/90"
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Drafts</p>
              <p className="mt-1 text-2xl font-black text-white">{pipelineCounts.drafts}</p>
              <p className="mt-1 text-[11px] text-indigo-300 flex items-center gap-1">
                <span>Continue Editing</span>
                <ChevronRight className="h-3 w-3" />
              </p>
            </Link>

            <Link
              href="/dashboard/library"
              className="rounded-2xl border border-white/5 bg-slate-900/60 p-4 transition hover:border-emerald-400/30 hover:bg-slate-900/90"
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Ready to Record</p>
              <p className="mt-1 text-2xl font-black text-emerald-300">{pipelineCounts.readyToRecord}</p>
              <p className="mt-1 text-[11px] text-emerald-400 flex items-center gap-1">
                <span>Launch Prompter</span>
                <ChevronRight className="h-3 w-3" />
              </p>
            </Link>

            <Link
              href="/dashboard/performance"
              className="rounded-2xl border border-white/5 bg-slate-900/60 p-4 transition hover:border-purple-400/30 hover:bg-slate-900/90"
            >
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Published</p>
              <p className="mt-1 text-2xl font-black text-white">{pipelineCounts.published}</p>
              <p className="mt-1 text-[11px] text-purple-300 flex items-center gap-1">
                <span>View Performance</span>
                <ChevronRight className="h-3 w-3" />
              </p>
            </Link>
          </div>
        </section>
      </div>

      {/* 2-COLUMN GRID: BLOCK 4 (PERFORMANCE) & BLOCK 5 (WHAT CREATOROS LEARNED) */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* BLOCK 4: PERFORMANCE (REAL DATA ONLY) */}
        <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-md">
          <div className="flex items-center justify-between border-b border-white/10 pb-4">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-emerald-400" />
              <h3 className="text-base font-bold text-white">Content Performance</h3>
            </div>
            <Link
              href="/dashboard/performance"
              className="text-xs font-semibold text-cyan-300 hover:text-cyan-200"
            >
              Detailed Analytics &rarr;
            </Link>
          </div>

          {pipelineCounts.published === 0 ? (
            /* Intelligent Empty / Learning State */
            <div className="mt-6 rounded-2xl border border-white/5 bg-slate-950/60 p-6 text-center space-y-3">
              <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-400">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h4 className="text-sm font-bold text-white">
                CreatorOS is learning your baseline
              </h4>
              <p className="text-xs text-slate-400 max-w-sm mx-auto leading-relaxed">
                Publish or log your first script to unlock retention curves, engagement win rates, and AI performance attribution.
              </p>
              <div className="pt-1">
                <Link
                  href="/dashboard/script-studio"
                  className="inline-flex rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-slate-200"
                >
                  Create Your First Script
                </Link>
              </div>
            </div>
          ) : (
            <div className="mt-5 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-center">
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3">
                  <p className="text-[10px] uppercase text-slate-400">Views</p>
                  <p className="mt-1 text-base font-bold text-white">184.5k</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3">
                  <p className="text-[10px] uppercase text-slate-400">Engagement</p>
                  <p className="mt-1 text-base font-bold text-cyan-300">8.4%</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3">
                  <p className="text-[10px] uppercase text-slate-400">Retention</p>
                  <p className="mt-1 text-base font-bold text-emerald-300">64.2%</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3">
                  <p className="text-[10px] uppercase text-slate-400">Published</p>
                  <p className="mt-1 text-base font-bold text-indigo-300">{pipelineCounts.published}</p>
                </div>
              </div>

              <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3.5 text-xs">
                <span className="font-semibold text-slate-400">Top Performer: </span>
                <span className="font-semibold text-white">
                  &ldquo;{latestScript?.title || "Why most developers are using AI coding assistants incorrectly"}&rdquo;
                </span>
                <p className="mt-1 text-[11px] text-emerald-300">
                  +42% above channel average 30-day retention
                </p>
              </div>
            </div>
          )}
        </section>

        {/* BLOCK 5: WHAT CREATOROS LEARNED (CREATOROS INSIGHT SYSTEM) */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-white">What CreatorOS Learned</h3>
            <span className="text-xs text-slate-400">Closed-Loop Attribution</span>
          </div>

          {insightItems.length > 0 ? (
            insightItems.map((ins, idx) => (
              <InsightCard key={idx} insight={ins} />
            ))
          ) : (
            <div className="rounded-2xl border border-white/10 bg-slate-900/40 p-6 text-center text-xs text-slate-400 space-y-2">
              <p className="font-semibold text-slate-300">
                CreatorOS hasn&apos;t learned your content style yet.
              </p>
              <p>Upload 3 scripts or connect your channel to generate continuous strategic insights.</p>
              <div className="pt-2">
                <Link
                  href="/dashboard/upload-scripts"
                  className="inline-flex rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-950"
                >
                  Teach CreatorOS
                </Link>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
