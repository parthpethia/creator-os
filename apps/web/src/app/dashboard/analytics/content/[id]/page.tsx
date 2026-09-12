"use client";

import React, { useEffect, useState, useMemo } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Eye,
  Heart,
  MessageCircle,
  Share2,
  Bookmark,
  Clock,
  TrendingUp,
  BarChart3,
  ExternalLink,
  Sparkles,
  RefreshCw,
} from "lucide-react";

import { useUserContext } from "@/lib/auth/user-context";
import {
  getContentDetail,
  triggerAIAnalysis,
  type ContentDetail,
} from "@/lib/api/analytics";

function MetricPill({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: string | number | null;
  icon: React.ElementType;
}) {
  return (
    <div className="rounded-xl border border-white/5 bg-slate-900/60 p-3 text-center">
      <Icon className="h-4 w-4 mx-auto mb-1 text-slate-400" />
      <p className="text-lg font-extrabold text-white">{value ?? "—"}</p>
      <p className="text-[10px] text-slate-500 uppercase tracking-wider">{label}</p>
    </div>
  );
}

export default function ContentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const contentId = params.id as string;
  const { user, session } = useUserContext();
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const [detail, setDetail] = useState<ContentDetail | null>(null);
  const [aiAnalysis, setAiAnalysis] = useState<Record<string, unknown> | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  const opts = useMemo(
    () => (userId && authToken ? { userId, authToken } : undefined),
    [userId, authToken],
  );

  useEffect(() => {
    if (!opts || !contentId) return;
    const load = async () => {
      setIsLoading(true);
      try {
        const data = await getContentDetail(contentId, opts);
        setDetail(data);
      } catch {
        // Content not found
      } finally {
        setIsLoading(false);
      }
    };
    void load();
  }, [opts, contentId]);

  const handleAIAnalyze = async () => {
    if (!opts || isAnalyzing) return;
    setIsAnalyzing(true);
    try {
      const result = await triggerAIAnalysis(contentId, opts);
      setAiAnalysis(result);
    } finally {
      setIsAnalyzing(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-20">
        <RefreshCw className="h-5 w-5 animate-spin text-cyan-400" />
        <span className="ml-2 text-sm text-slate-400">Loading content...</span>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="rounded-2xl border border-white/10 bg-slate-900/70 p-10 text-center">
        <p className="text-sm text-slate-400">Content not found.</p>
        <Link href="/dashboard/analytics" className="text-xs text-cyan-300 mt-2 inline-block">
          ← Back to Analytics
        </Link>
      </div>
    );
  }

  const content = detail.content as Record<string, unknown>;
  const metrics = detail.latest_metrics as Record<string, unknown>;
  const timeline = detail.timeline as Record<string, unknown>[];
  const comparison = detail.comparison as Record<string, number>;
  const baseline = detail.baseline as Record<string, number>;

  const formatNumber = (n: unknown) => {
    if (n == null) return "—";
    const num = Number(n);
    if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`;
    if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
    return num.toLocaleString();
  };

  return (
    <div className="space-y-6">
      {/* Back + Header */}
      <div className="flex items-center gap-3">
        <button
          onClick={() => router.back()}
          className="rounded-xl border border-white/10 bg-slate-900 p-2 hover:bg-slate-800 transition"
        >
          <ArrowLeft className="h-4 w-4 text-slate-400" />
        </button>
        <div className="flex-1 min-w-0">
          <p className="text-xs text-slate-500 uppercase tracking-wider">Content Detail</p>
          <h1 className="text-lg font-extrabold text-white truncate">
            {(content.title || content.caption || "Untitled") as string}
          </h1>
        </div>
        {content.url ? (
          <a
            href={content.url as string}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-xl border border-white/10 bg-slate-900 p-2 hover:bg-slate-800 transition"
          >
            <ExternalLink className="h-4 w-4 text-cyan-300" />
          </a>
        ) : null}
      </div>

      {/* Content Info */}
      <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5 backdrop-blur-md">
        <div className="flex flex-col sm:flex-row gap-5">
          {content.thumbnail_url ? (
            <div className="w-full sm:w-48 h-28 rounded-xl overflow-hidden bg-slate-800 flex-shrink-0">
              <img src={content.thumbnail_url as string} alt="" className="w-full h-full object-cover" />
            </div>
          ) : null}
          <div className="flex-1">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-bold px-2 py-0.5 rounded border bg-red-500/20 text-red-300 border-red-400/30">
                {content.platform as string}
              </span>
              <span className="text-xs text-slate-400">
                {content.content_type as string}
              </span>
              {content.published_at ? (
                <span className="text-xs text-slate-500">
                  <Clock className="h-3 w-3 inline mr-0.5" />
                  {new Date(content.published_at as string).toLocaleDateString()}
                </span>
              ) : null}
            </div>
            {content.description ? (
              <p className="text-xs text-slate-400 line-clamp-3">
                {(content.description as string).slice(0, 300)}
              </p>
            ) : null}
          </div>
        </div>
      </section>

      {/* Latest Metrics Grid */}
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
        <MetricPill label="Views" value={formatNumber(metrics.views)} icon={Eye} />
        <MetricPill label="Likes" value={formatNumber(metrics.likes)} icon={Heart} />
        <MetricPill label="Comments" value={formatNumber(metrics.comments)} icon={MessageCircle} />
        <MetricPill label="Shares" value={formatNumber(metrics.shares)} icon={Share2} />
        <MetricPill label="Saves" value={formatNumber(metrics.saves)} icon={Bookmark} />
        <MetricPill
          label="Score"
          value={metrics.performance_score != null ? Number(metrics.performance_score).toFixed(0) : "—"}
          icon={BarChart3}
        />
      </div>

      {/* Vs Baseline */}
      {Object.keys(comparison).length > 0 && (
        <section className="rounded-2xl border border-cyan-400/20 bg-cyan-950/10 p-5">
          <h3 className="text-sm font-bold text-white mb-3 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-cyan-400" />
            vs. Your Baseline
          </h3>
          <div className="grid sm:grid-cols-2 gap-3">
            {comparison.views_vs_median != null && (
              <div className="rounded-xl bg-slate-900/70 p-3">
                <p className="text-xs text-slate-400">Views vs Median</p>
                <p className={`text-lg font-extrabold ${comparison.views_vs_median >= 1 ? "text-emerald-400" : "text-rose-400"}`}>
                  {comparison.views_vs_median.toFixed(1)}×
                </p>
              </div>
            )}
            {comparison.score_vs_median != null && (
              <div className="rounded-xl bg-slate-900/70 p-3">
                <p className="text-xs text-slate-400">Score vs Median</p>
                <p className={`text-lg font-extrabold ${comparison.score_vs_median >= 1 ? "text-emerald-400" : "text-rose-400"}`}>
                  {comparison.score_vs_median.toFixed(1)}×
                </p>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Performance Timeline */}
      {timeline.length > 1 && (
        <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5">
          <h3 className="text-sm font-bold text-white mb-4 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-purple-400" />
            Performance Over Time
          </h3>
          <div className="flex items-end gap-1 h-32">
            {timeline.slice(0, 30).reverse().map((snap, i) => {
              const score = Number(snap.performance_score ?? 0);
              const maxScore = Math.max(...timeline.map((s) => Number(s.performance_score ?? 0)), 1);
              const height = Math.max(2, (score / maxScore) * 100);
              return (
                <div
                  key={i}
                  className="flex-1 rounded-t bg-gradient-to-t from-purple-500/60 to-purple-300/30 hover:from-purple-400/80 transition"
                  style={{ height: `${height}%` }}
                  title={`Score: ${score.toFixed(0)} — ${snap.snapshot_at}`}
                />
              );
            })}
          </div>
        </section>
      )}

      {/* AI Analysis */}
      <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            AI Analysis
          </h3>
          <button
            onClick={handleAIAnalyze}
            disabled={isAnalyzing}
            className="rounded-xl bg-cyan-500/10 border border-cyan-400/20 px-3 py-1.5 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/20 transition disabled:opacity-50"
          >
            {isAnalyzing ? (
              <RefreshCw className="h-3 w-3 animate-spin inline mr-1" />
            ) : (
              <Sparkles className="h-3 w-3 inline mr-1" />
            )}
            {isAnalyzing ? "Analyzing..." : "Analyze Performance"}
          </button>
        </div>

        {aiAnalysis?.analysis ? (
          <div className="space-y-3 text-xs text-slate-300">
            {typeof aiAnalysis.analysis === "object" && aiAnalysis.analysis !== null ? (
              <>
                {(aiAnalysis.analysis as Record<string, unknown>).summary && (
                  <p className="font-semibold text-white">
                    {(aiAnalysis.analysis as Record<string, unknown>).summary as string}
                  </p>
                )}
                {Array.isArray((aiAnalysis.analysis as Record<string, unknown>).what_worked) && (
                  <div>
                    <p className="font-bold text-emerald-400 mb-1">✓ What Worked</p>
                    <ul className="list-disc list-inside space-y-0.5 text-slate-400">
                      {((aiAnalysis.analysis as Record<string, unknown>).what_worked as string[]).map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {Array.isArray((aiAnalysis.analysis as Record<string, unknown>).what_to_repeat) && (
                  <div>
                    <p className="font-bold text-cyan-400 mb-1">↻ Repeat</p>
                    <ul className="list-disc list-inside space-y-0.5 text-slate-400">
                      {((aiAnalysis.analysis as Record<string, unknown>).what_to_repeat as string[]).map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            ) : (
              <p>{String(aiAnalysis.analysis)}</p>
            )}
          </div>
        ) : aiAnalysis?.message ? (
          <p className="text-xs text-slate-500">{String(aiAnalysis.message)}</p>
        ) : (
          <p className="text-xs text-slate-500">
            Click &quot;Analyze Performance&quot; to get AI-powered insights about this content.
          </p>
        )}
      </section>
    </div>
  );
}
