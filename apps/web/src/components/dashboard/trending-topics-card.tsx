"use client";

import { useEffect, useState, useCallback } from "react";
import {
  TrendingUp,
  RefreshCw,
  ExternalLink,
  Clock,
  AlertCircle,
  Zap,
  Globe,
} from "lucide-react";
import { getTrends, refreshTrends } from "../../lib/api";
import type { TrendSignalOut, TrendRefreshResponse } from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";

// ---------------------------------------------------------------------------
// Source badge
// ---------------------------------------------------------------------------

const SOURCE_CONFIG: Record<string, { label: string; color: string; dotColor: string }> = {
  google_trends: {
    label: "Google Trends",
    color: "border-blue-400/25 bg-blue-400/10 text-blue-300",
    dotColor: "bg-blue-400",
  },
  reddit: {
    label: "Reddit",
    color: "border-orange-400/25 bg-orange-400/10 text-orange-300",
    dotColor: "bg-orange-400",
  },
  rss: {
    label: "RSS",
    color: "border-amber-400/25 bg-amber-400/10 text-amber-300",
    dotColor: "bg-amber-400",
  },
  youtube: {
    label: "YouTube",
    color: "border-red-400/25 bg-red-400/10 text-red-300",
    dotColor: "bg-red-400",
  },
  twitter: {
    label: "Twitter/X",
    color: "border-sky-400/25 bg-sky-400/10 text-sky-300",
    dotColor: "bg-sky-400",
  },
};

function SourceBadge({ source }: { source: string }) {
  const config = SOURCE_CONFIG[source] ?? {
    label: source,
    color: "border-white/10 bg-white/5 text-slate-400",
    dotColor: "bg-slate-500",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium ${config.color}`}
    >
      <span className={`inline-block h-1.5 w-1.5 rounded-full ${config.dotColor}`} />
      {config.label}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Freshness label
// ---------------------------------------------------------------------------

function FreshnessLabel({ fetchedAt }: { fetchedAt: string }) {
  const ago = getTimeAgo(fetchedAt);
  return (
    <span className="inline-flex items-center gap-1 text-[10px] text-slate-500">
      <Clock className="w-3 h-3" />
      {ago}
    </span>
  );
}

function getTimeAgo(isoDate: string): string {
  try {
    const date = new Date(isoDate);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMin = Math.floor(diffMs / 60000);
    if (diffMin < 1) return "just now";
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHrs = Math.floor(diffMin / 60);
    if (diffHrs < 24) return `${diffHrs}h ago`;
    const diffDays = Math.floor(diffHrs / 24);
    return `${diffDays}d ago`;
  } catch {
    return "unknown";
  }
}

// ---------------------------------------------------------------------------
// Score bar
// ---------------------------------------------------------------------------

function ScoreBar({ score, label }: { score: number; label: string }) {
  // Score is 0-100 range
  const pct = Math.min(Math.max(score, 0), 100);
  const color =
    pct >= 70
      ? "from-emerald-500 to-cyan-500"
      : pct >= 40
        ? "from-amber-500 to-yellow-500"
        : "from-slate-600 to-slate-500";

  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] text-slate-500 w-16 shrink-0">{label}</span>
      <div className="flex-1 h-1 bg-white/5 rounded-full overflow-hidden">
        <div
          className={`h-full bg-gradient-to-r ${color} rounded-full transition-all duration-500`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-[10px] text-slate-400 w-8 text-right font-medium">
        {Math.round(pct)}
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Trend signal row
// ---------------------------------------------------------------------------

function TrendRow({ signal }: { signal: TrendSignalOut }) {
  return (
    <div className="group p-3 rounded-xl bg-white/[0.02] border border-white/5 hover:bg-white/[0.04] hover:border-white/10 transition-all duration-200">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1.5">
            <SourceBadge source={signal.source} />
            <FreshnessLabel fetchedAt={signal.fetched_at} />
          </div>
          <h3 className="text-sm font-medium text-white leading-snug line-clamp-2">
            {signal.topic}
          </h3>
          {signal.description && (
            <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
              {signal.description}
            </p>
          )}
        </div>

        {signal.url && (
          <a
            href={signal.url}
            target="_blank"
            rel="noopener noreferrer"
            className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-white/10 transition-colors shrink-0"
            aria-label={`Open ${signal.topic} in new tab`}
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>

      <div className="mt-2.5 space-y-1">
        <ScoreBar score={signal.trend_score} label="Trend" />
        <ScoreBar score={signal.momentum_score} label="Momentum" />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function TrendingTopicsCard() {
  const { user, session } = useUserContext();
  const [trends, setTrends] = useState<TrendSignalOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastRefresh, setLastRefresh] = useState<TrendRefreshResponse | null>(null);

  const loadTrends = useCallback(async () => {
    if (!user?.id || !session?.access_token) {
      setLoading(false);
      return;
    }
    try {
      const data = await getTrends({ authToken: session.access_token, limit: 10 });
      setTrends(data);
    } catch (err) {
      console.error("Failed to load trends", err);
    } finally {
      setLoading(false);
    }
  }, [user?.id, session?.access_token]);

  useEffect(() => {
    loadTrends();
  }, [loadTrends]);

  const handleRefresh = async () => {
    if (!session?.access_token || refreshing) return;
    setRefreshing(true);
    try {
      const result = await refreshTrends({ authToken: session.access_token });
      setLastRefresh(result);
      // Reload trends after ingestion
      await loadTrends();
    } catch (err) {
      console.error("Failed to refresh trends", err);
    } finally {
      setRefreshing(false);
    }
  };

  // ── Loading skeleton ──
  if (loading) {
    return (
      <section
        id="trending-topics-card"
        className="rounded-2xl border border-white/5 bg-[#0f1115] p-6 animate-pulse"
      >
        <div className="h-6 w-48 bg-white/5 rounded mb-6" />
        <div className="space-y-3">
          <div className="h-24 bg-white/5 rounded-xl" />
          <div className="h-24 bg-white/5 rounded-xl" />
          <div className="h-24 bg-white/5 rounded-xl" />
        </div>
      </section>
    );
  }

  // ── Empty state: no trends available ──
  if (trends.length === 0 && !refreshing) {
    return (
      <section
        id="trending-topics-card"
        className="rounded-2xl border border-white/5 bg-[#0f1115] p-6"
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 rounded-lg border border-violet-500/20">
              <Globe className="w-5 h-5 text-violet-400" />
            </div>
            <h2 className="text-lg font-semibold text-white">
              Trending Topics
            </h2>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-violet-500/10 text-violet-300 border border-violet-500/20 hover:bg-violet-500/20 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Fetch Trends
          </button>
        </div>

        <div className="p-4 rounded-xl bg-white/[0.02] border border-dashed border-white/10 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-slate-500 shrink-0 mt-0.5" />
          <div>
            <p className="text-sm text-slate-300 font-medium">
              No trends available yet
            </p>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Click &ldquo;Fetch Trends&rdquo; to discover what&apos;s trending across Google, Reddit, and
              creator communities. Trends are sourced live — no fabricated data.
            </p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section
      id="trending-topics-card"
      className="rounded-2xl border border-white/5 bg-[#0f1115] p-6"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 rounded-lg border border-violet-500/20">
            <TrendingUp className="w-5 h-5 text-violet-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">
              Trending Topics
            </h2>
            <p className="text-[11px] text-slate-500">
              Live signals from Google Trends, Reddit & RSS
            </p>
          </div>
        </div>

        <button
          onClick={handleRefresh}
          disabled={refreshing}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white/5 text-slate-300 border border-white/10 hover:bg-white/10 hover:text-white transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Fetching…" : "Refresh"}
        </button>
      </div>

      {/* Refresh status banner */}
      {lastRefresh && lastRefresh.status !== "completed" && (
        <div className="mb-4 p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
          <div className="flex items-center gap-2">
            <Zap className="w-3.5 h-3.5 text-amber-400" />
            <p className="text-xs text-amber-300 font-medium">
              {lastRefresh.status === "partial"
                ? `Partial refresh: ${lastRefresh.sources_succeeded.length}/${lastRefresh.sources_attempted.length} sources succeeded`
                : "Refresh failed — showing cached trends"}
            </p>
          </div>
          {lastRefresh.sources_failed.length > 0 && (
            <p className="text-[10px] text-amber-400/70 mt-1">
              Unavailable: {lastRefresh.sources_failed.join(", ")}
            </p>
          )}
        </div>
      )}

      {/* Trend list */}
      <div className="space-y-2.5">
        {trends.map((signal) => (
          <TrendRow key={signal.id} signal={signal} />
        ))}
      </div>

      {/* Footer freshness */}
      <div className="mt-4 pt-3 border-t border-white/5 flex items-center justify-between">
        <span className="text-[10px] text-slate-600">
          {trends.length} trend{trends.length !== 1 ? "s" : ""} · Live market data
        </span>
        {trends[0] && (
          <FreshnessLabel fetchedAt={trends[0].fetched_at} />
        )}
      </div>
    </section>
  );
}
