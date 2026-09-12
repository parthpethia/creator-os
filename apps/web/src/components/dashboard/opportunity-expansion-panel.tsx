"use client";

import { useEffect, useState, useCallback } from "react";
import {
  Sparkles,
  RefreshCw,
  AlertTriangle,
  Info,
  ChevronDown,
  ChevronUp,
  Target,
  Zap,
  TrendingUp,
  LayoutTemplate,
  Crosshair,
  Lightbulb,
  MessageSquare,
  FastForward,
  ShieldAlert,
} from "lucide-react";
import {
  getOpportunityExpansions,
  generateOpportunityExpansions,
  getExpansionExplanation,
} from "../../lib/api";
import type {
  OpportunityExpansionOut,
  OpportunityExpansionGenerateResponse,
  OpportunityExpansionExplanationOut,
} from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";

// ---------------------------------------------------------------------------
// Configs & Helpers
// ---------------------------------------------------------------------------

const EXPANSION_CONFIG: Record<
  string,
  { label: string; icon: any; color: string; bg: string }
> = {
  contrarian: {
    label: "Contrarian",
    icon: Crosshair,
    color: "text-rose-400",
    bg: "bg-rose-400/10 border-rose-400/20",
  },
  authority: {
    label: "Authority",
    icon: Target,
    color: "text-emerald-400",
    bg: "bg-emerald-400/10 border-emerald-400/20",
  },
  storytelling: {
    label: "Storytelling",
    icon: MessageSquare,
    color: "text-violet-400",
    bg: "bg-violet-400/10 border-violet-400/20",
  },
  tactical_breakdown: {
    label: "Tactical",
    icon: LayoutTemplate,
    color: "text-cyan-400",
    bg: "bg-cyan-400/10 border-cyan-400/20",
  },
  audience_pain_point: {
    label: "Pain Point",
    icon: ShieldAlert,
    color: "text-amber-400",
    bg: "bg-amber-400/10 border-amber-400/20",
  },
  future_prediction: {
    label: "Prediction",
    icon: FastForward,
    color: "text-fuchsia-400",
    bg: "bg-fuchsia-400/10 border-fuchsia-400/20",
  },
};

function ScoreBar({ score, label, invertDanger = false }: { score: number; label: string, invertDanger?: boolean }) {
  const pct = Math.min(Math.max(score, 0), 100);
  
  let color = "from-slate-600 to-slate-500";
  if (invertDanger) {
      if (pct >= 70) color = "from-rose-500 to-red-500";
      else if (pct >= 40) color = "from-amber-500 to-yellow-500";
      else color = "from-emerald-500 to-cyan-500";
  } else {
      if (pct >= 60) color = "from-emerald-500 to-cyan-500";
      else if (pct >= 30) color = "from-amber-500 to-yellow-500";
  }

  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] text-slate-500 w-16 shrink-0 font-medium uppercase tracking-wider">{label}</span>
      <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
        <div
          className={`h-full bg-gradient-to-r ${color} rounded-full transition-all duration-500`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-[10px] text-slate-400 w-6 text-right font-medium">
        {Math.round(pct)}
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Expansion Card Component
// ---------------------------------------------------------------------------

function ExpansionCard({
  expansion,
  authToken,
}: {
  expansion: OpportunityExpansionOut;
  authToken: string;
}) {
  const [expanded, setExpanded] = useState(false);
  const [explanation, setExplanation] = useState<OpportunityExpansionExplanationOut | null>(null);
  const [loadingExpl, setLoadingExpl] = useState(false);

  const config = EXPANSION_CONFIG[expansion.expansion_type] || {
    label: expansion.expansion_type,
    icon: Lightbulb,
    color: "text-slate-400",
    bg: "bg-slate-800 border-slate-700",
  };
  const Icon = config.icon;

  const handleToggle = async () => {
    if (expanded) {
      setExpanded(false);
      return;
    }
    setExpanded(true);
    if (!explanation) {
      setLoadingExpl(true);
      try {
        const data = await getExpansionExplanation(expansion.id, { authToken });
        setExplanation(data);
      } catch (err) {
        console.error("Failed to load explanation", err);
      } finally {
        setLoadingExpl(false);
      }
    }
  };

  return (
    <div className="group rounded-xl bg-[#14151a] border border-white/5 hover:border-white/10 transition-all duration-200 flex flex-col">
      {/* Header Banner */}
      <div className={`px-4 py-2 border-b border-white/5 flex items-center justify-between ${config.bg}`}>
          <div className="flex items-center gap-2">
              <Icon className={`w-3.5 h-3.5 ${config.color}`} />
              <span className={`text-[10px] font-bold uppercase tracking-widest ${config.color}`}>
                  {config.label}
              </span>
          </div>
          {expansion.novelty_score >= 80 && (
              <span className="text-[10px] font-medium text-amber-300 flex items-center gap-1 bg-amber-400/10 px-2 py-0.5 rounded-full border border-amber-400/20">
                  <Sparkles className="w-3 h-3" />
                  Highly Unique
              </span>
          )}
      </div>

      <div className="p-4 flex-1 flex flex-col">
        <h3 className="text-base font-semibold text-white leading-snug mb-3">
          {expansion.angle_title}
        </h3>
        
        <div className="space-y-3 mb-4 flex-1">
            <div className="bg-white/[0.02] p-3 rounded-lg border border-white/5">
                <span className="text-[10px] font-medium text-slate-500 uppercase tracking-wider mb-1 block">The Hook</span>
                <p className="text-sm text-slate-300 leading-relaxed font-medium">&ldquo;{expansion.hook_angle}&rdquo;</p>
            </div>
            
            <div className="bg-white/[0.02] p-3 rounded-lg border border-white/5">
                <span className="text-[10px] font-medium text-slate-500 uppercase tracking-wider mb-1 block">Strategic Positioning</span>
                <p className="text-xs text-slate-400 leading-relaxed">{expansion.strategic_positioning}</p>
            </div>
        </div>

        {/* Scores */}
        <div className="space-y-2 mb-4 pt-3 border-t border-white/5">
          <ScoreBar score={expansion.novelty_score} label="Novelty" />
          <ScoreBar score={expansion.alignment_score} label="Alignment" />
          <ScoreBar score={expansion.saturation_risk} label="Saturation" invertDanger={true} />
        </div>

        <button
          onClick={handleToggle}
          className="w-full py-2 flex items-center justify-center gap-1.5 text-xs font-medium text-slate-400 bg-white/[0.02] hover:bg-white/[0.05] border border-white/5 rounded-lg transition-colors"
        >
          {expanded ? "Hide Details" : "Why this works"}
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>

        {/* Expanded Area */}
        {expanded && (
          <div className="mt-3 pt-3 border-t border-white/5 space-y-3 animate-in fade-in slide-in-from-top-2 duration-200">
             {loadingExpl ? (
                 <div className="flex items-center justify-center py-4 text-xs text-slate-500 gap-2">
                     <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Loading logic...
                 </div>
             ) : explanation ? (
                 <>
                    {explanation.warnings.length > 0 && (
                        <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20">
                            <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-400 mb-1">
                                <AlertTriangle className="w-3.5 h-3.5" />
                                Confidence Warning
                            </div>
                            <ul className="list-disc list-inside space-y-0.5">
                                {explanation.warnings.map((w, i) => (
                                    <li key={i} className="text-[10px] text-amber-300/80 leading-snug">{w}</li>
                                ))}
                            </ul>
                        </div>
                    )}

                    <div>
                        <span className="text-[10px] font-medium text-slate-500 uppercase tracking-wider mb-1 block">Why this angle?</span>
                        <p className="text-xs text-slate-300 leading-relaxed">{explanation.why_this_angle}</p>
                    </div>

                    <div>
                        <span className="text-[10px] font-medium text-slate-500 uppercase tracking-wider mb-1 block">Differentiation</span>
                        <p className="text-xs text-emerald-400/90 leading-relaxed font-medium">{explanation.differentiation_reason}</p>
                    </div>

                    <div className="grid grid-cols-2 gap-3 p-3 bg-black/20 rounded-lg border border-white/5 mt-2">
                         <div>
                             <span className="text-[9px] font-medium text-slate-500 uppercase tracking-wider mb-0.5 block">DNA Fit</span>
                             <p className="text-[10px] text-slate-400 leading-snug">{explanation.dna_alignment_detail}</p>
                         </div>
                         <div>
                             <span className="text-[9px] font-medium text-slate-500 uppercase tracking-wider mb-0.5 block">Audience Fit</span>
                             <p className="text-[10px] text-slate-400 leading-snug">{explanation.audience_fit_detail}</p>
                         </div>
                    </div>
                 </>
             ) : (
                 <div className="text-xs text-red-400 text-center py-2">Failed to load explanation.</div>
             )}
          </div>
        )}
      </div>
    </div>
  );
}


// ---------------------------------------------------------------------------
// Main Component
// ---------------------------------------------------------------------------

export function OpportunityExpansionPanel({ trendMatchId }: { trendMatchId: string }) {
  const { user, session } = useUserContext();
  const [expansions, setExpansions] = useState<OpportunityExpansionOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [lastGenResult, setLastGenResult] = useState<OpportunityExpansionGenerateResponse | null>(null);

  const loadData = useCallback(async () => {
    if (!session?.access_token || !trendMatchId) {
        setLoading(false);
        return;
    }
    setLoading(true);
    try {
      const data = await getOpportunityExpansions(trendMatchId, { authToken: session.access_token });
      setExpansions(data);
    } catch (err) {
      console.error("Failed to load expansions", err);
    } finally {
      setLoading(false);
    }
  }, [trendMatchId, session?.access_token]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerate = async () => {
    if (!session?.access_token || generating || !trendMatchId) return;
    setGenerating(true);
    try {
      const res = await generateOpportunityExpansions(trendMatchId, { authToken: session.access_token });
      setLastGenResult(res);
      await loadData(); // Reload the list
    } catch (err) {
      console.error("Generation failed", err);
    } finally {
      setGenerating(false);
    }
  };

  if (!trendMatchId) return null;

  if (loading && expansions.length === 0) {
      return (
          <div className="animate-pulse space-y-4">
              <div className="h-8 w-48 bg-white/5 rounded-lg"></div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {[1,2,3].map(i => <div key={i} className="h-64 bg-white/5 rounded-xl border border-white/5"></div>)}
              </div>
          </div>
      );
  }

  return (
    <div className="space-y-6">
        {/* Header Area */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
             <div>
                <h2 className="text-xl font-semibold text-white flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-indigo-400" />
                    Strategic Angles
                </h2>
                <p className="text-sm text-slate-400 mt-1">
                    Differentiated positioning generated from your Creator DNA.
                </p>
             </div>
             
             <button
                onClick={handleGenerate}
                disabled={generating}
                className="flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-500/10 text-indigo-300 border border-indigo-500/20 hover:bg-indigo-500/20 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Zap className={`w-4 h-4 ${generating ? "animate-pulse" : ""}`} />
                {generating ? "Generating Angles..." : expansions.length > 0 ? "Regenerate Angles" : "Generate Angles"}
              </button>
        </div>

        {/* Status Banner */}
        {lastGenResult && (
            <div className={`p-4 rounded-xl border ${
                lastGenResult.status === 'completed' ? 'bg-emerald-500/10 border-emerald-500/20' :
                lastGenResult.status === 'weak_dna' ? 'bg-amber-500/10 border-amber-500/20' :
                'bg-slate-500/10 border-slate-500/20'
            }`}>
                <div className="flex items-start gap-3">
                    {lastGenResult.status === 'completed' ? <Target className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" /> : 
                     lastGenResult.status === 'weak_dna' ? <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" /> :
                     <Info className="w-5 h-5 text-slate-400 shrink-0 mt-0.5" />}
                     
                     <div>
                         <h4 className={`text-sm font-semibold mb-1 ${
                              lastGenResult.status === 'completed' ? 'text-emerald-300' :
                              lastGenResult.status === 'weak_dna' ? 'text-amber-300' : 'text-slate-300'
                         }`}>
                             {lastGenResult.confidence_summary}
                         </h4>
                         <p className="text-xs text-slate-400 leading-relaxed mb-2">
                             Generated {lastGenResult.expansions_generated} angles. 
                             Filtered {lastGenResult.generic_angles_filtered} generic takes.
                             {lastGenResult.low_novelty_detected > 0 && ` Detected ${lastGenResult.low_novelty_detected} angles with low novelty.`}
                         </p>
                         
                         {lastGenResult.warnings.length > 0 && (
                             <ul className="mt-2 space-y-1">
                                 {lastGenResult.warnings.map((w, i) => (
                                     <li key={i} className="text-[11px] text-amber-400/80 flex items-center gap-1.5">
                                         <div className="w-1 h-1 rounded-full bg-amber-400/50" /> {w}
                                     </li>
                                 ))}
                             </ul>
                         )}
                     </div>
                </div>
            </div>
        )}

        {/* Empty State */}
        {expansions.length === 0 && !generating && (
            <div className="text-center py-16 px-4 rounded-2xl border border-dashed border-white/10 bg-white/[0.02]">
                <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-indigo-500/10 flex items-center justify-center border border-indigo-500/20">
                    <Crosshair className="w-8 h-8 text-indigo-400" />
                </div>
                <h3 className="text-lg font-medium text-white mb-2">No Angles Generated Yet</h3>
                <p className="text-sm text-slate-400 max-w-md mx-auto mb-6">
                    Stop chasing generic trends. Generate differentiated strategic angles tailored specifically to your unique DNA and audience.
                </p>
                <button
                    onClick={handleGenerate}
                    className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium bg-indigo-600 text-white hover:bg-indigo-700 transition-colors shadow-lg shadow-indigo-500/20"
                >
                    <Zap className="w-4 h-4" /> Generate Strategic Angles
                </button>
            </div>
        )}

        {/* Grid */}
        {expansions.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 lg:gap-6 items-stretch">
                {expansions.map((exp) => (
                    <ExpansionCard key={exp.id} expansion={exp} authToken={session?.access_token ?? ""} />
                ))}
            </div>
        )}
    </div>
  );
}
