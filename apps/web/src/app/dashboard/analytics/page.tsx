"use client";

import React, { useEffect, useState, useMemo } from "react";
import Link from "next/link";
import {
  TrendingUp,
  TrendingDown,
  Eye,
  Heart,
  MessageCircle,
  Share2,
  BarChart3,
  Zap,
  Users,
  Layers,
  ArrowUpRight,
  ArrowDownRight,
  Sparkles,
  RefreshCw,
  Filter,
  ChevronDown,
  ExternalLink,
  Lightbulb,
  Target,
  Clock,
} from "lucide-react";

import { useUserContext } from "../../../lib/auth/user-context";
import {
  getAnalyticsOverview,
  getAnalyticsContent,
  getAnalyticsTrends,
  getTopContent,
  getPerformanceInsights,
  type AnalyticsOverview,
  type ContentPerformanceItem,
  type TrendDataPoint,
  type PerformanceInsight,
} from "../../../lib/api/analytics";

// -- Metric Card Component --
function MetricCard({
  label,
  value,
  change,
  icon: Icon,
  color = "cyan",
}: {
  label: string;
  value: string | number;
  change?: number | null;
  icon: React.ElementType;
  color?: string;
}) {
  const colorMap: Record<string, string> = {
    cyan: "from-cyan-500/20 to-cyan-600/5 border-cyan-400/20 text-cyan-300",
    purple: "from-purple-500/20 to-purple-600/5 border-purple-400/20 text-purple-300",
    emerald: "from-emerald-500/20 to-emerald-600/5 border-emerald-400/20 text-emerald-300",
    amber: "from-amber-500/20 to-amber-600/5 border-amber-400/20 text-amber-300",
    rose: "from-rose-500/20 to-rose-600/5 border-rose-400/20 text-rose-300",
  };

  return (
    <div
      className={`rounded-2xl border bg-gradient-to-br p-5 backdrop-blur-md ${colorMap[color] || colorMap.cyan}`}
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          {label}
        </span>
        <Icon className="h-4 w-4 opacity-60" />
      </div>
      <div className="text-2xl font-extrabold text-white">{value}</div>
      {change !== undefined && change !== null && (
        <div className="mt-1 flex items-center gap-1 text-xs font-semibold">
          {change >= 0 ? (
            <ArrowUpRight className="h-3 w-3 text-emerald-400" />
          ) : (
            <ArrowDownRight className="h-3 w-3 text-rose-400" />
          )}
          <span className={change >= 0 ? "text-emerald-400" : "text-rose-400"}>
            {change >= 0 ? "+" : ""}
            {change.toFixed(1)}%
          </span>
          <span className="text-slate-500">vs prev period</span>
        </div>
      )}
    </div>
  );
}

// -- Simple Bar Chart Component --
function MiniChart({ data, dataKey }: { data: TrendDataPoint[]; dataKey: keyof TrendDataPoint }) {
  if (!data.length) return <div className="h-32 flex items-center justify-center text-xs text-slate-500">No data</div>;

  const values = data.map((d) => Number(d[dataKey]) || 0);
  const max = Math.max(...values, 1);

  return (
    <div className="flex items-end gap-[2px] h-32">
      {data.map((point, i) => {
        const val = Number(point[dataKey]) || 0;
        const height = Math.max(2, (val / max) * 100);
        return (
          <div
            key={point.date}
            className="flex-1 rounded-t bg-gradient-to-t from-cyan-500/60 to-cyan-300/30 hover:from-cyan-400/80 hover:to-cyan-200/50 transition-all cursor-pointer group relative"
            style={{ height: `${height}%` }}
            title={`${point.date}: ${val.toLocaleString()}`}
          >
            <div className="absolute -top-6 left-1/2 -translate-x-1/2 hidden group-hover:block text-[10px] text-white bg-slate-800 px-1.5 py-0.5 rounded whitespace-nowrap">
              {val.toLocaleString()}
            </div>
          </div>
        );
      })}
    </div>
  );
}

// -- Content Row Component --
function ContentRow({ item }: { item: ContentPerformanceItem }) {
  const perf = item.performance;
  const platformBadge: Record<string, string> = {
    youtube: "bg-red-500/20 text-red-300 border-red-400/30",
    instagram: "bg-fuchsia-500/20 text-fuchsia-300 border-fuchsia-400/30",
    tiktok: "bg-cyan-500/20 text-cyan-300 border-cyan-400/30",
  };

  return (
    <Link
      href={`/dashboard/analytics/content/${item.id}`}
      className="flex items-center gap-4 rounded-xl border border-white/5 bg-slate-900/50 p-3 hover:bg-slate-800/70 transition group"
    >
      {/* Thumbnail */}
      <div className="w-16 h-10 rounded-lg bg-slate-800 flex-shrink-0 overflow-hidden">
        {item.thumbnail_url ? (
          <img src={item.thumbnail_url} alt="" className="w-full h-full object-cover" />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-slate-600">
            <Layers className="h-4 w-4" />
          </div>
        )}
      </div>

      {/* Title */}
      <div className="flex-1 min-w-0">
        <p className="text-xs font-semibold text-white truncate">
          {item.title || item.caption || "Untitled"}
        </p>
        <div className="flex items-center gap-2 mt-0.5">
          <span
            className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${platformBadge[item.platform] || "bg-slate-700 text-slate-300"}`}
          >
            {item.platform}
          </span>
          <span className="text-[10px] text-slate-500">
            {item.published_at
              ? new Date(item.published_at).toLocaleDateString()
              : "—"}
          </span>
        </div>
      </div>

      {/* Metrics */}
      <div className="hidden sm:flex items-center gap-6 text-xs text-slate-300">
        <div className="text-center">
          <p className="text-white font-bold">{perf?.views?.toLocaleString() ?? "—"}</p>
          <p className="text-[10px] text-slate-500">Views</p>
        </div>
        <div className="text-center">
          <p className="text-white font-bold">
            {perf?.engagement_rate != null ? `${perf.engagement_rate}%` : "—"}
          </p>
          <p className="text-[10px] text-slate-500">Engage</p>
        </div>
        <div className="text-center">
          <p className="text-white font-bold">
            {perf?.performance_score != null
              ? perf.performance_score.toFixed(0)
              : "—"}
          </p>
          <p className="text-[10px] text-slate-500">Score</p>
        </div>
      </div>

      <ExternalLink className="h-3.5 w-3.5 text-slate-600 group-hover:text-cyan-400 transition" />
    </Link>
  );
}

// -- Main Analytics Dashboard --
export default function AnalyticsPage() {
  const { user, session } = useUserContext();
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [content, setContent] = useState<ContentPerformanceItem[]>([]);
  const [trends, setTrends] = useState<TrendDataPoint[]>([]);
  const [insights, setInsights] = useState<PerformanceInsight[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [platformFilter, setPlatformFilter] = useState<string>("");
  const [daysFilter, setDaysFilter] = useState(30);

  const opts = useMemo(
    () => (userId && authToken ? { userId, authToken } : undefined),
    [userId, authToken],
  );

  useEffect(() => {
    if (!opts) {
      setIsLoading(false);
      return;
    }

    const load = async () => {
      setIsLoading(true);
      try {
        const [ov, ct, tr, ins] = await Promise.all([
          getAnalyticsOverview(
            { platform: platformFilter || undefined, days: daysFilter },
            opts,
          ).catch(() => null),
          getAnalyticsContent(
            { platform: platformFilter || undefined, limit: 20 },
            opts,
          ).catch(() => ({ items: [], total: 0, limit: 20, offset: 0 })),
          getAnalyticsTrends(
            { platform: platformFilter || undefined, days: daysFilter },
            opts,
          ).catch(() => ({ trends: [], period_days: daysFilter, granularity: "day" })),
          getPerformanceInsights({ status: "pending", limit: 5 }, opts).catch(
            () => [],
          ),
        ]);

        setOverview(ov);
        setContent(ct.items);
        setTrends(tr.trends);
        setInsights(ins);
      } finally {
        setIsLoading(false);
      }
    };

    void load();
  }, [opts, platformFilter, daysFilter]);

  const formatNumber = (n: number) => {
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
    return n.toLocaleString();
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-400">
              Social Intelligence
            </span>
            <h1 className="text-3xl font-extrabold text-white md:text-4xl">
              Analytics
            </h1>
            <p className="max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
              Performance data from your connected platforms — what worked, why,
              and what to create next.
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {/* Platform Filter */}
            <div className="relative">
              <select
                value={platformFilter}
                onChange={(e) => setPlatformFilter(e.target.value)}
                className="appearance-none rounded-xl border border-white/10 bg-slate-900 px-3 py-2 pr-8 text-xs font-semibold text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value="">All Platforms</option>
                <option value="youtube">YouTube</option>
                <option value="instagram">Instagram</option>
              </select>
              <ChevronDown className="absolute right-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400 pointer-events-none" />
            </div>

            {/* Date Range Filter */}
            <div className="relative">
              <select
                value={daysFilter}
                onChange={(e) => setDaysFilter(Number(e.target.value))}
                className="appearance-none rounded-xl border border-white/10 bg-slate-900 px-3 py-2 pr-8 text-xs font-semibold text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days</option>
                <option value={90}>Last 90 days</option>
                <option value={365}>Last year</option>
              </select>
              <ChevronDown className="absolute right-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400 pointer-events-none" />
            </div>
          </div>
        </div>
      </section>

      {isLoading ? (
        <div className="flex items-center justify-center py-20">
          <RefreshCw className="h-5 w-5 animate-spin text-cyan-400" />
          <span className="ml-2 text-sm text-slate-400">
            Loading analytics...
          </span>
        </div>
      ) : !overview?.has_data ? (
        <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-10 text-center backdrop-blur-md">
          <BarChart3 className="h-12 w-12 text-slate-600 mx-auto mb-4" />
          <h2 className="text-lg font-bold text-white mb-2">
            No performance data yet
          </h2>
          <p className="text-sm text-slate-400 max-w-md mx-auto mb-6">
            Connect your YouTube or Instagram account to start importing your
            content and performance metrics.
          </p>
          <Link
            href="/dashboard/settings"
            className="inline-flex items-center gap-2 rounded-2xl bg-white px-5 py-2.5 text-xs font-bold text-slate-950 shadow hover:bg-slate-200 transition"
          >
            <Zap className="h-4 w-4" />
            Connect a Platform
          </Link>
        </section>
      ) : (
        <>
          {/* Overview Metrics */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
            <MetricCard
              label="Total Views"
              value={formatNumber(overview!.total_views)}
              change={overview!.changes?.views_change_pct}
              icon={Eye}
              color="cyan"
            />
            <MetricCard
              label="Engagement Rate"
              value={
                overview!.avg_engagement_rate != null
                  ? `${overview!.avg_engagement_rate}%`
                  : "—"
              }
              change={overview!.changes?.engagement_change_pct}
              icon={Heart}
              color="rose"
            />
            <MetricCard
              label="Net Followers"
              value={formatNumber(overview!.net_followers)}
              icon={Users}
              color="purple"
            />
            <MetricCard
              label="Content Published"
              value={overview!.content_count}
              icon={Layers}
              color="emerald"
            />
            <MetricCard
              label="Avg Views / Content"
              value={formatNumber(overview!.avg_views_per_content)}
              icon={BarChart3}
              color="amber"
            />
          </div>

          {/* Charts Row */}
          <div className="grid md:grid-cols-2 gap-4">
            <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5 backdrop-blur-md">
              <h3 className="text-sm font-bold text-white mb-4 flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-cyan-400" />
                Views Over Time
              </h3>
              <MiniChart data={trends} dataKey="views" />
              {trends.length > 0 && (
                <div className="flex justify-between mt-2 text-[10px] text-slate-500">
                  <span>{trends[0]?.date}</span>
                  <span>{trends[trends.length - 1]?.date}</span>
                </div>
              )}
            </section>

            <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5 backdrop-blur-md">
              <h3 className="text-sm font-bold text-white mb-4 flex items-center gap-2">
                <Heart className="h-4 w-4 text-rose-400" />
                Engagement Over Time
              </h3>
              <MiniChart data={trends} dataKey="likes" />
              {trends.length > 0 && (
                <div className="flex justify-between mt-2 text-[10px] text-slate-500">
                  <span>{trends[0]?.date}</span>
                  <span>{trends[trends.length - 1]?.date}</span>
                </div>
              )}
            </section>
          </div>

          {/* AI Insights */}
          {insights.length > 0 && (
            <section className="rounded-2xl border border-cyan-400/20 bg-cyan-950/10 p-5 backdrop-blur-md">
              <h3 className="text-sm font-bold text-white mb-3 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-cyan-400" />
                AI Noticed
              </h3>
              <div className="space-y-3">
                {insights.map((insight) => (
                  <div
                    key={insight.id}
                    className="rounded-xl border border-white/5 bg-slate-900/50 p-4"
                  >
                    <p className="text-xs font-bold text-white mb-1">
                      {insight.title}
                    </p>
                    {insight.observation && (
                      <p className="text-xs text-slate-300 mb-2">
                        {insight.observation}
                      </p>
                    )}
                    {insight.evidence && (
                      <p className="text-[11px] text-slate-400 italic">
                        Evidence: {insight.evidence}
                      </p>
                    )}
                    {insight.confidence != null && (
                      <div className="mt-2 flex items-center gap-2">
                        <div className="h-1.5 flex-1 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-cyan-300"
                            style={{
                              width: `${Math.round(insight.confidence * 100)}%`,
                            }}
                          />
                        </div>
                        <span className="text-[10px] text-slate-400 font-mono">
                          {Math.round(insight.confidence * 100)}% confidence
                        </span>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Content Performance Table */}
          <section className="rounded-2xl border border-white/10 bg-slate-900/70 p-5 backdrop-blur-md">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Target className="h-4 w-4 text-purple-400" />
                Content Performance
              </h3>
              <Link
                href="/dashboard/settings"
                className="text-xs text-cyan-300 hover:text-cyan-200 font-semibold"
              >
                Manage Connections →
              </Link>
            </div>

            {content.length > 0 ? (
              <div className="space-y-2">
                {content.map((item) => (
                  <ContentRow key={item.id} item={item} />
                ))}
              </div>
            ) : (
              <div className="py-8 text-center text-sm text-slate-500">
                No content imported yet. Sync your connected platforms to see
                performance data.
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
