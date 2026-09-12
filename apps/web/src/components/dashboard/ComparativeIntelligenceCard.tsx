"use client";

import { useEffect, useState } from "react";
import { AlertCircle, BrainCircuit, CheckCircle, TrendingUp, HelpCircle } from "lucide-react";
import { getComparisonsIntelligence } from "../../lib/api/comparisons";
import type { ComparativeIntelligenceStatsOut } from "../../lib/api/types";
import { useUserContext } from "../../lib/auth/user-context";

export function ComparativeIntelligenceCard() {
  const { user, session } = useUserContext();
  const [stats, setStats] = useState<ComparativeIntelligenceStatsOut | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchIntel = async () => {
      if (!user?.id || !session?.access_token) {
        setIsLoading(false);
        return;
      }
      try {
        const data = await getComparisonsIntelligence({ authToken: session.access_token });
        setStats(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load comparative intelligence");
      } finally {
        setIsLoading(false);
      }
    };
    void fetchIntel();
  }, [user?.id, session?.access_token]);

  if (isLoading) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8 animate-pulse">
        <div className="h-6 w-1/3 bg-white/10 rounded mb-4" />
        <div className="h-20 bg-white/5 rounded" />
      </section>
    );
  }

  if (error) {
    return (
      <section className="rounded-2xl border border-rose-300/20 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Comparative Intelligence</p>
        <p className="mt-2 text-sm text-rose-200">
          Unable to load comparative intelligence right now. Try refreshing the page.
        </p>
      </section>
    );
  }

  if (!stats) {
    return null;
  }

  if (stats.completed_comparisons === 0) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Comparative Intelligence</p>
        <p className="mt-2 text-sm text-slate-300">
          Generate scripts in Comparative Mode to build baseline vs intelligence analytics.
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border border-indigo-300/20 bg-[#0f1115] p-6 md:p-8">
      <div className="flex items-center gap-3 mb-6">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/10">
          <BrainCircuit className="h-5 w-5 text-indigo-400" />
        </div>
        <div>
          <h2 className="text-lg font-semibold text-white md:text-xl">Comparative Intelligence</h2>
          <p className="text-xs text-indigo-300/70">Based on {stats.completed_comparisons} validated generation sessions</p>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        {/* Metric 1: AI vs Creator Trust */}
        <div className="rounded-xl border border-white/10 bg-white/5 p-5">
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400">AI Recommendation Trust</p>
          <div className="mt-3 flex items-end gap-2">
            <p className="text-3xl font-bold text-white">{stats.ai_vs_creator_match_rate}%</p>
            <p className="mb-1 text-xs text-slate-400">match rate</p>
          </div>
          <p className="mt-2 text-xs text-slate-300">
            {stats.ai_vs_creator_match_rate > 70 
              ? "High alignment between CreatorOS predictive scoring and your editorial judgment."
              : "You frequently select formats different from system recommendations. Review Surprise Winners below."}
          </p>
        </div>

        {/* Metric 2: Mode Performance */}
        <div className="md:col-span-2 rounded-xl border border-white/10 bg-white/5 p-5">
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400 mb-3">Goal-Specific Mode Performance</p>
          <div className="space-y-3">
            {stats.mode_performance.map((m) => (
              <div key={m.mode} className="flex items-center justify-between">
                <div className="w-1/3">
                  <p className="text-sm font-medium text-slate-200 capitalize">{m.mode.replace("_", " ")}</p>
                </div>
                <div className="w-1/3 flex items-center justify-center gap-2">
                  <span className="text-xs px-2 py-1 bg-white/10 rounded-full text-slate-300">
                    Selected {m.times_selected}x
                  </span>
                </div>
                <div className="w-1/3 text-right">
                  <p className="text-xs text-emerald-400">Avg Resonance: {m.average_resonance_score}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Surprise Winners Section */}
      {stats.surprise_winners.length > 0 && (
        <div className="mt-6 border-t border-white/10 pt-6">
          <p className="text-xs uppercase tracking-[0.14em] text-amber-400/80 mb-4 flex items-center gap-2">
            <AlertCircle className="w-4 h-4" /> Surprise Winners
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            {stats.surprise_winners.map((sw, i) => (
              <div key={i} className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-4">
                <div className="flex justify-between items-start">
                  <div>
                    <p className="text-xs text-slate-400 line-clamp-1 mb-1">Generated: {new Date(sw.created_at).toLocaleDateString()}</p>
                    <p className="text-sm font-medium text-white capitalize">Selected: {sw.selected_mode.replace("_", " ")}</p>
                    <p className="text-xs text-slate-400 capitalize">Bypassed: {sw.recommended_mode.replace("_", " ")}</p>
                  </div>
                </div>
                {sw.selection_reason && (
                  <div className="mt-3 p-2 rounded bg-black/30 border border-white/5">
                    <p className="text-xs italic text-slate-300">&ldquo;{sw.selection_reason}&rdquo;</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
