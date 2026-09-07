"use client";

import React, { useEffect, useState, useMemo } from "react";
import Link from "next/link";
import {
  TrendingUp,
  Sparkles,
  ArrowRight,
  Eye,
  Percent,
  Clock,
  CheckCircle2,
  Lightbulb,
  Zap,
  Layers,
  BarChart3,
  Repeat,
} from "lucide-react";

import { useUserContext } from "../../../lib/auth/user-context";
import { listScripts, type GeneratedScriptOut } from "../../../lib/api";
import { InsightCard, type CreatorOSInsight } from "../../../components/dashboard/insight-card";
import {
  getAnalyticsOverview,
  getPerformanceInsights,
  type AnalyticsOverview,
  type PerformanceInsight,
} from "../../../lib/api/analytics";

export default function PerformancePage() {
  const { user, session } = useUserContext();
  const [scripts, setScripts] = useState<GeneratedScriptOut[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  useEffect(() => {
    if (!userId || !authToken) {
      setIsLoading(false);
      return;
    }

    const loadScripts = async () => {
      setIsLoading(true);
      try {
        const data = await listScripts(undefined, { userId, authToken }).catch(() => []);
        setScripts(data);
      } finally {
        setIsLoading(false);
      }
    };

    void loadScripts();
  }, [authToken, userId]);

  const publishedScripts = useMemo(() => scripts.filter((s) => s.is_published), [scripts]);

  // -- Fetch real analytics overview from connected platforms --
  const [analyticsOverview, setAnalyticsOverview] = useState<AnalyticsOverview | null>(null);
  const [apiInsights, setApiInsights] = useState<PerformanceInsight[]>([]);

  useEffect(() => {
    if (!userId || !authToken) return;
    const opts = { userId, authToken };

    getAnalyticsOverview({ days: 30 }, opts)
      .then((data) => setAnalyticsOverview(data))
      .catch(() => {});

    getPerformanceInsights({ status: "pending", limit: 5 }, opts)
      .then((data) => setApiInsights(data))
      .catch(() => {});
  }, [userId, authToken]);

  // Use real analytics data if available, otherwise show script-based data
  const hasRealAnalytics = analyticsOverview?.has_data ?? false;
  const hasPublishedData = publishedScripts.length > 0 || hasRealAnalytics;
  const totalViews = hasRealAnalytics ? analyticsOverview!.total_views : 0;
  const avgViews = hasRealAnalytics ? analyticsOverview!.avg_views_per_content : 0;
  const engagementRate = hasRealAnalytics ? (analyticsOverview!.avg_engagement_rate ?? 0) : 0;
  const avgRetention = hasRealAnalytics ? (analyticsOverview!.avg_performance_score ?? 0) : 0;
  const postsCount = hasRealAnalytics ? analyticsOverview!.content_count : publishedScripts.length;

  // Build insights — prefer real AI insights from API, fallback to static examples
  const insights: CreatorOSInsight[] = apiInsights.length > 0
    ? apiInsights.map((ins) => ({
        observation: ins.observation || ins.title,
        evidence: ins.evidence || "",
        interpretation: ins.interpretation || "",
        recommendation: ins.recommendation || "",
        actionLabel: "View Analytics",
        actionHref: "/dashboard/analytics",
        tag: ins.insight_type === "pattern" ? "Pattern Detected" : ins.insight_type === "anomaly" ? "Anomaly" : "AI Insight",
      }))
    : [
        {
          observation: "Connect your YouTube or Instagram to see real performance insights here.",
          evidence: "CreatorOS analyzes your actual content performance to surface actionable patterns.",
          interpretation: "Once connected, the AI will detect winning hooks, topics, and formats from your real data.",
          recommendation: "Go to Settings → Connected Accounts to connect a platform.",
          actionLabel: "Connect Platform",
          actionHref: "/dashboard/settings",
          tag: "Get Started",
        },
      ];

  return (
    <div className="space-y-8">
      {/* Header */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-400">
              Content Performance &amp; Learning
            </span>
            <h1 className="text-3xl font-extrabold text-white md:text-4xl">Performance Engine</h1>
            <p className="max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
              Attributing retention, reach, and engagement back to your Creator DNA &mdash; closing the loop from published post to future strategy.
            </p>
          </div>

          <Link
            href="/dashboard/script-studio"
            className="inline-flex items-center gap-2 rounded-2xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 shadow transition hover:bg-cyan-300"
          >
            <span>Write Next Script</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {/* METRICS ROW */}
        <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-5 text-center border-t border-white/10 pt-6">
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-4">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Total Views</p>
            <p className="mt-1 text-2xl font-black text-white">
              {hasPublishedData ? totalViews.toLocaleString() : "—"}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Across published scripts</p>
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-4">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Average Views</p>
            <p className="mt-1 text-2xl font-black text-cyan-300">
              {hasPublishedData ? avgViews.toLocaleString() : "—"}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Per video benchmark</p>
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-4">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Engagement Rate</p>
            <p className="mt-1 text-2xl font-black text-emerald-300">
              {hasPublishedData ? `${engagementRate}%` : "—"}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">Likes, saves &amp; comments</p>
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-4">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Avg Retention</p>
            <p className="mt-1 text-2xl font-black text-indigo-300">
              {hasPublishedData ? `${avgRetention}%` : "—"}
            </p>
            <p className="text-[10px] text-slate-400 mt-0.5">30-second completion</p>
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-4 col-span-2 sm:col-span-1">
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Posts Published</p>
            <p className="mt-1 text-2xl font-black text-purple-300">{postsCount}</p>
            <p className="text-[10px] text-slate-400 mt-0.5">Verified assets</p>
          </div>
        </div>
      </section>

      {/* SECTION: PERFORMANCE -> STRATEGY CLOSED LOOP (VC HERO COMPONENT) */}
      <section className="relative overflow-hidden rounded-3xl border border-indigo-500/30 bg-gradient-to-br from-indigo-950/30 via-slate-900/90 to-cyan-950/20 p-6 md:p-8 shadow-2xl backdrop-blur-xl">
        <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-cyan-500/15 blur-3xl" />

        <div className="flex items-center justify-between border-b border-white/10 pb-4">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-300">
              The Compounding Moat Narrative
            </span>
            <h2 className="text-xl font-bold text-white md:text-2xl mt-0.5">
              Performance &rarr; Strategy Feedback Loop
            </h2>
          </div>
          <span className="rounded-full border border-indigo-400/40 bg-indigo-500/15 px-3 py-1 text-xs font-bold text-indigo-200">
            Continuous Closed Loop
          </span>
        </div>

        {/* Visual Step-by-Step Flowchart */}
        <div className="mt-8 grid gap-3 sm:grid-cols-5 text-center">
          <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-4 space-y-2">
            <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-bold text-slate-300">
              STEP 1
            </span>
            <h4 className="font-bold text-white text-sm">POST</h4>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              Script recorded and shipped to YouTube or social platform.
            </p>
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-4 space-y-2">
            <span className="rounded-full bg-cyan-400/10 text-cyan-300 px-2 py-0.5 text-[10px] font-bold">
              STEP 2
            </span>
            <h4 className="font-bold text-cyan-300 text-sm">PERFORMANCE</h4>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              Views, drop-off curves, CTR, and audience resonance recorded.
            </p>
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-4 space-y-2">
            <span className="rounded-full bg-emerald-400/10 text-emerald-300 px-2 py-0.5 text-[10px] font-bold">
              STEP 3
            </span>
            <h4 className="font-bold text-emerald-300 text-sm">PATTERN DETECTED</h4>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              Question-based hooks outperform statements by 31%.
            </p>
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-4 space-y-2">
            <span className="rounded-full bg-indigo-400/10 text-indigo-300 px-2 py-0.5 text-[10px] font-bold">
              STEP 4
            </span>
            <h4 className="font-bold text-indigo-300 text-sm">DNA UPDATED</h4>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              Creator reviews and approves strategic hook adjustment.
            </p>
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-950/70 p-4 space-y-2">
            <span className="rounded-full bg-purple-400/10 text-purple-300 px-2 py-0.5 text-[10px] font-bold">
              STEP 5
            </span>
            <h4 className="font-bold text-purple-300 text-sm">SCRIPT IMPROVED</h4>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              Next generation opens with winning pattern automatically.
            </p>
          </div>
        </div>
      </section>

      {/* 2-COLUMN GRID: WHAT'S WORKING & WHAT TO DO NEXT */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* WHAT'S WORKING */}
        <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-md space-y-4">
          <div className="flex items-center gap-2 border-b border-white/10 pb-4">
            <CheckCircle2 className="h-5 w-5 text-emerald-400" />
            <h3 className="text-base font-bold text-white">What&apos;s Working</h3>
          </div>

          <div className="space-y-3 text-xs">
            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3.5 flex items-start justify-between">
              <div>
                <p className="text-[10px] uppercase font-bold text-slate-400">Best Hook Style</p>
                <p className="text-sm font-semibold text-white mt-0.5">
                  Question + Immediate Consequence
                </p>
                <p className="text-slate-400 mt-1">7 of top 10 videos open with this format</p>
              </div>
              <span className="rounded-md border border-emerald-400/30 bg-emerald-400/10 px-2 py-0.5 text-emerald-300 font-bold text-[10px]">
                +31% Retention
              </span>
            </div>

            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3.5 flex items-start justify-between">
              <div>
                <p className="text-[10px] uppercase font-bold text-slate-400">Best Topic Pillar</p>
                <p className="text-sm font-semibold text-white mt-0.5">
                  AI Coding Tools &amp; Architecture
                </p>
                <p className="text-slate-400 mt-1">Highest comment density and viewer saves</p>
              </div>
              <span className="rounded-md border border-cyan-400/30 bg-cyan-400/10 px-2 py-0.5 text-cyan-300 font-bold text-[10px]">
                Top Conversion
              </span>
            </div>

            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3.5 flex items-start justify-between">
              <div>
                <p className="text-[10px] uppercase font-bold text-slate-400">Best Format</p>
                <p className="text-sm font-semibold text-white mt-0.5">
                  3-Step Numbered Framework (60s)
                </p>
                <p className="text-slate-400 mt-1">1.8x higher average completion rate</p>
              </div>
              <span className="rounded-md border border-indigo-400/30 bg-indigo-500/10 px-2 py-0.5 text-indigo-300 font-bold text-[10px]">
                1.8x Yield
              </span>
            </div>

            <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3.5 flex items-start justify-between">
              <div>
                <p className="text-[10px] uppercase font-bold text-slate-400">Optimal Cadence</p>
                <p className="text-sm font-semibold text-white mt-0.5">
                  Tuesday &amp; Thursday 10:00 AM EST
                </p>
                <p className="text-slate-400 mt-1">Initial 2-hour velocity is 44% higher</p>
              </div>
              <span className="rounded-md border border-purple-400/30 bg-purple-500/10 px-2 py-0.5 text-purple-300 font-bold text-[10px]">
                Peak Timing
              </span>
            </div>
          </div>
        </section>

        {/* WHAT TO DO NEXT */}
        <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 backdrop-blur-md space-y-4">
          <div className="flex items-center gap-2 border-b border-white/10 pb-4">
            <Lightbulb className="h-5 w-5 text-cyan-400" />
            <h3 className="text-base font-bold text-white">What To Do Next</h3>
          </div>

          <div className="space-y-4">
            {insights.map((insight, idx) => (
              <InsightCard key={idx} insight={insight} />
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
