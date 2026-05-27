"use client";

import { useEffect, useState, useCallback } from "react";
import {
  Sparkles,
  RefreshCw,
  ExternalLink,
  AlertTriangle,
  Info,
  ChevronDown,
  ChevronUp,
  Shield,
  Target,
  Zap,
  TrendingUp,
} from "lucide-react";
import {
  getTrendMatches,
  refreshTrendMatches,
  getTrendMatchExplanation,
} from "../../lib/api";
import type {
  TrendMatchOut,
  TrendMatchRefreshResponse,
  TrendMatchExplanationOut,
} from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";
import { OpportunityExpansionPanel } from "./opportunity-expansion-panel";

// ---------------------------------------------------------------------------
// Confidence badge
// ---------------------------------------------------------------------------

const CONFIDENCE_CONFIG: Record<
  string,
  { label: string; color: string; icon: typeof Shield }
> = {
  high: {
    label: "High Confidence",
    color: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300",
    icon: Shield,
  },
  medium: {
    label: "Medium Confidence",
    color: "border-amber-400/25 bg-amber-400/10 text-amber-300",
    icon: Target,
  },
  low: {
    label: "Low Confidence",
    color: "border-slate-400/25 bg-slate-400/10 text-slate-400",
    icon: Info,
  },
};

function ConfidenceBadge({ level }: { level: string }) {
  const config = CONFIDENCE_CONFIG[level] ?? CONFIDENCE_CONFIG.low;
  const Icon = config.icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${config.color}`}
    >
      <Icon className="w-3 h-3" />
      {config.label}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Format badge
// ---------------------------------------------------------------------------

const FORMAT_COLORS: Record<string, string> = {
  "short-form": "border-cyan-400/25 bg-cyan-400/10 text-cyan-300",
  "long-form": "border-violet-400/25 bg-violet-400/10 text-violet-300",
  carousel: "border-pink-400/25 bg-pink-400/10 text-pink-300",
  thread: "border-amber-400/25 bg-amber-400/10 text-amber-300",
};

function FormatBadge({ format }: { format: string }) {
  const color =
    FORMAT_COLORS[format] ?? "border-white/10 bg-white/5 text-slate-400";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${color}`}
    >
      {format}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Score bar
// ---------------------------------------------------------------------------

function ScoreBar({ score, label }: { score: number; label: string }) {
  const pct = Math.min(Math.max(score, 0), 100);
  const color =
    pct >= 60
      ? "from-emerald-500 to-cyan-500"
      : pct >= 30
        ? "from-amber-500 to-yellow-500"
        : "from-slate-600 to-slate-500";

  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] text-slate-500 w-20 shrink-0">{label}</span>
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
// Saturation warning
// ---------------------------------------------------------------------------

function SaturationIndicator({ score }: { score: number }) {
  if (score < 40) return null;
  const isHigh = score >= 70;
  return (
    <div
      className={`flex items-center gap-1.5 text-[10px] mt-1 ${isHigh ? "text-red-400" : "text-amber-400"}`}
    >
      <AlertTriangle className="w-3 h-3" />
      <span>
        {isHigh
          ? "High saturation — differentiation needed"
          : "Moderate saturation — early mover window closing"}
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Source badge (reused from trending-topics-card pattern)
// ---------------------------------------------------------------------------

const SOURCE_CONFIG: Record<string, { label: string; dotColor: string }> = {
  google_trends: { label: "Google", dotColor: "bg-blue-400" },
  reddit: { label: "Reddit", dotColor: "bg-orange-400" },
  rss: { label: "RSS", dotColor: "bg-amber-400" },
  youtube: { label: "YouTube", dotColor: "bg-red-400" },
  twitter: { label: "X", dotColor: "bg-sky-400" },
};

// ---------------------------------------------------------------------------
// Match row
// ---------------------------------------------------------------------------

function MatchRow({
  match,
  authToken,
  onSelect,
}: {
  match: TrendMatchOut;
  authToken: string;
  onSelect: (id: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [explanation, setExplanation] = useState<TrendMatchExplanationOut | null>(null);
  const [loadingExplanation, setLoadingExplanation] = useState(false);

  const sourceConfig = SOURCE_CONFIG[match.trend_source] ?? {
    label: match.trend_source,
    dotColor: "bg-slate-500",
  };

  const handleToggleExplanation = async () => {
    if (expanded) {
      setExpanded(false);
      return;
    }
    setExpanded(true);
    if (!explanation) {
      setLoadingExplanation(true);
      try {
        const data = await getTrendMatchExplanation(match.id, {
          authToken,
        });
        setExplanation(data);
      } catch (err) {
        console.error("Failed to load explanation", err);
      } finally {
        setLoadingExplanation(false);
      }
    }
  };

  return (
    <div className="group rounded-xl bg-white/[0.02] border border-white/5 hover:bg-white/[0.04] hover:border-white/10 transition-all duration-200 overflow-hidden">
      <div className="p-3">
        {/* Header row */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex-1 min-w-0 cursor-pointer" onClick={() => onSelect(match.id)}>
            {/* Badges row */}
            <div className="flex items-center gap-2 mb-1.5 flex-wrap">
              <span className="inline-flex items-center gap-1 text-[10px] text-slate-500">
                <span
                  className={`inline-block h-1.5 w-1.5 rounded-full ${sourceConfig.dotColor}`}
                />
                {sourceConfig.label}
              </span>
              <ConfidenceBadge level={match.confidence_level} />
              <FormatBadge format={match.recommended_content_format} />
            </div>

            {/* Topic */}
            <h3 className="text-sm font-medium text-white leading-snug line-clamp-2">
              {match.trend_topic}
            </h3>

            {/* Strategic reason */}
            <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
              {match.strategic_reason}
            </p>

            <SaturationIndicator score={match.saturation_score} />
          </div>

          <div className="flex items-center gap-1 shrink-0">
            {match.trend_url && (
              <a
                href={match.trend_url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-white/10 transition-colors"
                aria-label={`Open ${match.trend_topic} in new tab`}
              >
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        </div>

        {/* Score bars */}
        <div className="mt-2.5 space-y-1">
          <ScoreBar score={match.opportunity_score} label="Opportunity" />
          <ScoreBar score={match.dna_alignment_score} label="DNA Fit" />
          <ScoreBar score={match.audience_alignment_score} label="Audience" />
        </div>

        {/* Expand button */}
        <button
          onClick={handleToggleExplanation}
          className="mt-2 flex items-center gap-1 text-[10px] text-slate-500 hover:text-slate-300 transition-colors"
        >
          {expanded ? (
            <ChevronUp className="w-3 h-3" />
          ) : (
            <ChevronDown className="w-3 h-3" />
          )}
          {expanded ? "Hide" : "Why this fits your DNA"}
        </button>
        
        <button
            onClick={() => onSelect(match.id)}
            className="mt-2 ml-4 inline-flex items-center gap-1.5 px-3 py-1 rounded text-xs font-medium bg-fuchsia-500/10 text-fuchsia-300 hover:bg-fuchsia-500/20 transition-colors"
        >
            <Zap className="w-3.5 h-3.5" />
            Explore Strategic Angles
        </button>
      </div>

      {/* Expanded explanation */}
      {expanded && (
        <div className="px-3 pb-3 border-t border-white/5 pt-2.5 space-y-2 animate-in fade-in duration-200">
          {loadingExplanation ? (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <RefreshCw className="w-3 h-3 animate-spin" />
              Loading explanation…
            </div>
          ) : explanation ? (
            <>
              {explanation.insufficient_data_warnings.length > 0 && (
                <div className="p-2 rounded-lg bg-amber-500/10 border border-amber-500/20">
                  <div className="flex items-center gap-1.5 text-[10px] text-amber-300 font-medium">
                    <AlertTriangle className="w-3 h-3" />
                    Limited Data
                  </div>
                  {explanation.insufficient_data_warnings.map((w, i) => (
                    <p key={i} className="text-[10px] text-amber-400/70 mt-0.5">
                      • {w}
                    </p>
                  ))}
                </div>
              )}
              <ExplanationRow label="Niche Overlap" text={explanation.niche_overlap_explanation} />
              <ExplanationRow label="Tone" text={explanation.tone_compatibility_explanation} />
              <ExplanationRow label="Hook Style" text={explanation.hook_alignment_explanation} />
              <ExplanationRow label="Audience Fit" text={explanation.audience_fit_explanation} />
              <ExplanationRow label="Format" text={explanation.format_rationale} />
              {explanation.saturation_warning && (
                <ExplanationRow label="Saturation" text={explanation.saturation_warning} />
              )}
            </>
          ) : (
            <p className="text-[10px] text-slate-500">
              Unable to load explanation
            </p>
          )}
        </div>
      )}
    </div>
  );
}

function ExplanationRow({ label, text }: { label: string; text: string }) {
  if (!text) return null;
  return (
    <div className="flex gap-2">
      <span className="text-[10px] text-slate-500 w-20 shrink-0 font-medium">
        {label}
      </span>
      <span className="text-[10px] text-slate-400 leading-relaxed">{text}</span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function PersonalizedTrendsCard() {
  const { user, session } = useUserContext();
  const [matches, setMatches] = useState<TrendMatchOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastRefresh, setLastRefresh] = useState<TrendMatchRefreshResponse | null>(null);
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(null);

  const loadMatches = useCallback(async () => {
    if (!user?.id || !session?.access_token) {
      setLoading(false);
      return;
    }
    try {
      const data = await getTrendMatches({
        authToken: session.access_token,
        limit: 15,
      });
      setMatches(data);
    } catch (err) {
      console.error("Failed to load trend matches", err);
    } finally {
      setLoading(false);
    }
  }, [user?.id, session?.access_token]);

  useEffect(() => {
    loadMatches();
  }, [loadMatches]);

  const handleRefresh = async () => {
    if (!session?.access_token || refreshing) return;
    setRefreshing(true);
    try {
      const result = await refreshTrendMatches({
        authToken: session.access_token,
      });
      setLastRefresh(result);
      await loadMatches();
    } catch (err) {
      console.error("Failed to refresh trend matches", err);
    } finally {
      setRefreshing(false);
    }
  };

  // ── Loading skeleton ──
  if (loading) {
    return (
      <section
        id="personalized-trends-card"
        className="rounded-2xl border border-white/5 bg-[#0f1115] p-6 animate-pulse"
      >
        <div className="h-6 w-56 bg-white/5 rounded mb-6" />
        <div className="space-y-3">
          <div className="h-28 bg-white/5 rounded-xl" />
          <div className="h-28 bg-white/5 rounded-xl" />
          <div className="h-28 bg-white/5 rounded-xl" />
        </div>
      </section>
    );
  }

  // ── Empty / no matches state ──
  if (matches.length === 0 && !refreshing) {
    return (
      <section
        id="personalized-trends-card"
        className="rounded-2xl border border-white/5 bg-[#0f1115] p-6"
      >
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-gradient-to-br from-fuchsia-500/20 to-violet-500/20 rounded-lg border border-fuchsia-500/20">
              <Sparkles className="w-5 h-5 text-fuchsia-400" />
            </div>
            <h2 className="text-lg font-semibold text-white">
              Your Opportunities
            </h2>
          </div>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-fuchsia-500/10 text-fuchsia-300 border border-fuchsia-500/20 hover:bg-fuchsia-500/20 transition-colors disabled:opacity-50"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`}
            />
            Find Matches
          </button>
        </div>

        <div className="p-4 rounded-xl bg-white/[0.02] border border-dashed border-white/10 flex items-start gap-3">
          <Info className="w-5 h-5 text-slate-500 shrink-0 mt-0.5" />
          <div>
            <p className="text-sm text-slate-300 font-medium">
              No personalized matches yet
            </p>
            <p className="text-xs text-slate-500 mt-1 leading-relaxed">
              Click &ldquo;Find Matches&rdquo; to discover trends that align
              with your Creator DNA and audience. For best results, complete
              your DNA analysis and audience persona first.
            </p>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section
      id="personalized-trends-card"
      className="rounded-2xl border border-white/5 bg-[#0f1115] p-6"
    >
      {selectedMatchId ? (
        <div>
           <button 
             onClick={() => setSelectedMatchId(null)}
             className="mb-6 flex items-center gap-1 text-xs text-slate-400 hover:text-white transition-colors"
           >
              &larr; Back to all opportunities
           </button>
           <OpportunityExpansionPanel trendMatchId={selectedMatchId} />
        </div>
      ) : (
      <>
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-gradient-to-br from-fuchsia-500/20 to-violet-500/20 rounded-lg border border-fuchsia-500/20">
            <Sparkles className="w-5 h-5 text-fuchsia-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-white">
              Your Opportunities
            </h2>
            <p className="text-[11px] text-slate-500">
              Trends matched to your Creator DNA &amp; audience
            </p>
          </div>
        </div>

        <button
          onClick={handleRefresh}
          disabled={refreshing}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-white/5 text-slate-300 border border-white/10 hover:bg-white/10 hover:text-white transition-colors disabled:opacity-50"
        >
          <RefreshCw
            className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`}
          />
          {refreshing ? "Matching…" : "Refresh"}
        </button>
      </div>

      {/* Refresh status / confidence banner */}
      {lastRefresh && (
        <div
          className={`mb-4 p-3 rounded-lg border ${
            lastRefresh.status === "completed"
              ? "bg-emerald-500/10 border-emerald-500/20"
              : lastRefresh.status === "no_data"
                ? "bg-slate-500/10 border-slate-500/20"
                : "bg-amber-500/10 border-amber-500/20"
          }`}
        >
          <div className="flex items-center gap-2">
            <Zap
              className={`w-3.5 h-3.5 ${
                lastRefresh.status === "completed"
                  ? "text-emerald-400"
                  : "text-amber-400"
              }`}
            />
            <p
              className={`text-xs font-medium ${
                lastRefresh.status === "completed"
                  ? "text-emerald-300"
                  : "text-amber-300"
              }`}
            >
              {lastRefresh.matches_generated} matches from{" "}
              {lastRefresh.trends_evaluated} trends
              {lastRefresh.matches_skipped_low_fit > 0 &&
                ` · ${lastRefresh.matches_skipped_low_fit} filtered (weak fit)`}
            </p>
          </div>
          {lastRefresh.confidence_summary && (
            <p className="text-[10px] text-slate-400 mt-1">
              {lastRefresh.confidence_summary}
            </p>
          )}
          {!lastRefresh.creator_data_available && (
            <p className="text-[10px] text-amber-400/80 mt-1 flex items-center gap-1">
              <AlertTriangle className="w-3 h-3" />
              No Creator DNA found — run DNA analysis for better matches
            </p>
          )}
        </div>
      )}

      {/* Match list */}
      <div className="space-y-2.5">
        {matches.map((match) => (
          <MatchRow
            key={match.id}
            match={match}
            authToken={session?.access_token ?? ""}
            onSelect={setSelectedMatchId}
          />
        ))}
      </div>

      {/* Footer */}
      <div className="mt-4 pt-3 border-t border-white/5 flex items-center justify-between">
        <span className="text-[10px] text-slate-600">
          {matches.length} personalized{" "}
          {matches.length !== 1 ? "opportunities" : "opportunity"} · Creator-specific ranking
        </span>
        <span className="text-[10px] text-slate-600 flex items-center gap-1">
          <TrendingUp className="w-3 h-3" />
          Trend discovery is global · Ranking is yours
        </span>
      </div>
      </>
      )}
    </section>
  );
}
