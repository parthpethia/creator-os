"use client";

import { useEffect, useState } from "react";
import { TrendingUp, Users, Target, Lock, AlertCircle, Star } from "lucide-react";
import { getPerformanceIntelligence } from "../../lib/api";
import type { PerformanceIntelligenceOut } from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";

export function PerformanceIntelligenceCard() {
  const { user, session } = useUserContext();
  const [data, setData] = useState<PerformanceIntelligenceOut | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      if (!user?.id || !session?.access_token) {
        setLoading(false);
        return;
      }
      try {
        const intel = await getPerformanceIntelligence({ authToken: session.access_token });
        setData(intel);
      } catch (err) {
        console.error("Failed to load performance intelligence", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [user?.id, session?.access_token]);

  if (loading) {
    return (
      <div className="rounded-2xl border border-white/5 bg-[#0f1115] p-6 animate-pulse">
        <div className="h-6 w-48 bg-white/5 rounded mb-6"></div>
        <div className="space-y-4">
          <div className="h-20 bg-white/5 rounded"></div>
          <div className="h-20 bg-white/5 rounded"></div>
        </div>
      </div>
    );
  }

  if (!data || data.insufficient_data) {
    return (
      <div className="rounded-2xl border border-white/5 bg-[#0f1115] p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="p-2 bg-blue-500/10 rounded-lg">
            <Lock className="w-5 h-5 text-blue-400" />
          </div>
          <h2 className="text-lg font-semibold text-white">Performance Intelligence</h2>
        </div>
        <div className="p-4 rounded-xl bg-white/5 border border-white/10 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-gray-400 shrink-0 mt-0.5" />
          <div>
            <p className="text-sm text-gray-300 font-medium">Insufficient performance data</p>
            <p className="text-sm text-gray-400 mt-1">
              Track performance for at least 5 unique scripts to unlock performance intelligence and learn what actually works for your audience.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-white/5 bg-[#0f1115] p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-gradient-to-br from-blue-500/20 to-indigo-500/20 rounded-lg border border-blue-500/20">
            <TrendingUp className="w-5 h-5 text-blue-400" />
          </div>
          <h2 className="text-lg font-semibold text-white">Performance Intelligence</h2>
        </div>
        <div className="flex items-center gap-2">
          <span className="flex h-2 w-2 rounded-full bg-emerald-500 shadow-[0_0_12px_rgba(16,185,129,0.8)] animate-pulse" />
          <span className="text-xs font-medium text-emerald-400">Active</span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-6">
        <div className="p-4 rounded-xl bg-gradient-to-br from-white/5 to-transparent border border-white/5">
          <div className="flex items-center gap-2 mb-2">
            <Users className="w-4 h-4 text-blue-400" />
            <h3 className="text-xs font-medium text-gray-400 uppercase tracking-wider">Reach Score</h3>
          </div>
          <p className="text-2xl font-bold text-white">{data.reach_score}</p>
        </div>
        <div className="p-4 rounded-xl bg-gradient-to-br from-white/5 to-transparent border border-white/5">
          <div className="flex items-center gap-2 mb-2">
            <Target className="w-4 h-4 text-purple-400" />
            <h3 className="text-xs font-medium text-gray-400 uppercase tracking-wider">Resonance Score</h3>
          </div>
          <p className="text-2xl font-bold text-white">{data.resonance_score}</p>
        </div>
      </div>

      {data.ai_win_rate != null && (
        <div className="mb-6 p-4 rounded-xl bg-black/40 border border-white/5">
          <h3 className="text-sm font-medium text-white mb-4">Comparative Intelligence (AI vs Creator)</h3>
          
          <div className="space-y-4">
            <div>
              <div className="flex justify-between items-center text-xs mb-1">
                <span className="text-purple-400 font-medium">AI Intelligence Wins</span>
                <span className="text-white font-medium">{data.ai_win_rate}%</span>
              </div>
              <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                <div 
                  className="h-full bg-purple-500" 
                  style={{ width: `${data.ai_win_rate}%` }}
                />
              </div>
            </div>
            
            <div>
              <div className="flex justify-between items-center text-xs mb-1">
                <span className="text-blue-400 font-medium">Baseline (Creator) Wins</span>
                <span className="text-white font-medium">{data.baseline_win_rate}%</span>
              </div>
              <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                <div 
                  className="h-full bg-blue-500" 
                  style={{ width: `${data.baseline_win_rate}%` }}
                />
              </div>
            </div>

            {data.surprise_winners_count != null && data.surprise_winners_count > 0 && (
              <div className="mt-3 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                <p className="text-xs text-emerald-300 font-medium flex items-center gap-2">
                  <Star className="w-3.5 h-3.5" />
                  {data.surprise_winners_count} Surprise Winners detected!
                </p>
                <p className="text-[10px] text-emerald-400/70 mt-0.5">
                  Your raw intuition outperformed AI prediction. Keep leaning into these topics.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="space-y-6">
        <div>
          <h3 className="text-sm font-medium text-white mb-3">Winning Pattern</h3>
          <div className="p-4 rounded-xl bg-blue-500/5 border border-blue-500/10">
            <p className="text-sm text-blue-100 font-medium mb-1">Historically, this pattern performs best:</p>
            <p className="text-lg text-white font-semibold">{data.best_pattern}</p>
          </div>
        </div>

        <div>
          <h3 className="text-sm font-medium text-white mb-3">Strategic Recommendations</h3>
          <div className="space-y-2">
            {data.strategic_recommendations.map((rec: string, i: number) => (
              <div key={i} className="flex gap-3 text-sm text-gray-300">
                <span className="text-blue-400 shrink-0">•</span>
                <p>{rec}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="pt-4 border-t border-white/5">
          <div className="flex justify-between items-center text-xs">
            <span className="text-gray-500">System Confidence</span>
            <span className="text-gray-400 font-medium">{data.confidence_score}%</span>
          </div>
          <div className="mt-2 h-1 w-full bg-white/5 rounded-full overflow-hidden">
            <div 
              className="h-full bg-gradient-to-r from-blue-500 to-indigo-500" 
              style={{ width: `${data.confidence_score}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
