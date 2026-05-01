"use client";

import { TrendingUp, AlertCircle } from "lucide-react";
import type { GeneratedScriptOut } from "../../lib/api";

type Props = {
  script: GeneratedScriptOut | null;
};

export function PerformanceReviewPanel({ script }: Props) {
  if (!script) return null;

  const { performance_confidence, best_performing_pattern_used } = script;
  const isEnabled = performance_confidence >= 50;

  return (
    <div className="rounded-xl border border-white/10 bg-[#16181D] overflow-hidden">
      <div className="p-4 border-b border-white/5 flex items-center justify-between bg-white/[0.02]">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <TrendingUp className="w-4 h-4 text-blue-400" />
          Performance Context
        </h3>
        {isEnabled ? (
          <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-blue-500/10 text-blue-400 border border-blue-500/20">
            Active
          </span>
        ) : (
          <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-white/5 text-gray-400 border border-white/10">
            Learning
          </span>
        )}
      </div>

      <div className="p-4 space-y-4">
        {!isEnabled ? (
          <div className="flex items-start gap-3">
            <AlertCircle className="w-4 h-4 text-gray-500 shrink-0 mt-0.5" />
            <p className="text-xs text-gray-400 leading-relaxed">
              CreatorOS is still learning what performs best for your audience. Upload more performance snapshots to activate intelligence.
            </p>
          </div>
        ) : (
          <>
            <div>
              <p className="text-xs font-medium text-gray-400 mb-2 uppercase tracking-wider">Pattern Applied</p>
              <div className="p-3 rounded-lg bg-blue-500/5 border border-blue-500/10">
                <p className="text-sm text-blue-100 leading-relaxed">
                  Historically, <span className="font-semibold text-white">{best_performing_pattern_used}</span> patterns perform best for you. This script was optimized using that data.
                </p>
              </div>
            </div>

            <div className="space-y-2 pt-2">
              <div className="flex justify-between items-center text-xs">
                <span className="text-gray-400">Performance Confidence</span>
                <span className="text-white font-medium">{performance_confidence}%</span>
              </div>
              <div className="h-1.5 w-full bg-[#0f1115] rounded-full overflow-hidden">
                <div 
                  className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 rounded-full" 
                  style={{ width: `${performance_confidence}%` }}
                />
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
