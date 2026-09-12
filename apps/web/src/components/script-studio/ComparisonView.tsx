"use client";

import { useState, useEffect, useRef } from "react";
import { CheckCircle, AlertCircle, Info, Star } from "lucide-react";
import type { ComparisonOut, ComparisonVariantOut } from "../../lib/api/types";
import { handleComparisonAction } from "../../lib/api/comparisons";
import { useUserContext } from "../../lib/auth/user-context";
import { trackEvent, TelemetryEvent } from "../../lib/telemetry";

/**
 * Minimum time (ms) the user must spend in the comparison view before
 * unmounting counts as "abandonment".  Prevents false positives from
 * rapid back-navigation, page transitions, or HMR during development.
 */
const ABANDONMENT_DEBOUNCE_MS = 5_000;

type ComparisonViewProps = {
  comparison: ComparisonOut;
  onVariantSelected: (variant: ComparisonVariantOut) => void;
  onAbandoned: () => void;
};

export function ComparisonView({ comparison, onVariantSelected, onAbandoned }: ComparisonViewProps) {
  const { session } = useUserContext();
  const initialTab = comparison.last_mode_viewed || comparison.first_mode_viewed || "baseline";
  const [activeTab, setActiveTab] = useState<string>(initialTab);
  const [selectionReason, setSelectionReason] = useState(comparison.selection_reason || "");
  const [notSelectedReason, setNotSelectedReason] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // --- Debounced abandonment tracking ---
  const mountedAt = useRef(Date.now());
  const didComplete = useRef(false);
  const activeTabRef = useRef(activeTab);
  activeTabRef.current = activeTab;

  const markCompleted = () => { didComplete.current = true; };

  useEffect(() => {
    // TODO: Add Page Visibility API listener to detect tab-switch
    // abandonment in addition to component unmount.  For now, only
    // unmount-based tracking is implemented.
    return () => {
      if (didComplete.current) return;
      const elapsed = Date.now() - mountedAt.current;
      if (elapsed < ABANDONMENT_DEBOUNCE_MS) return;
      if (!session?.access_token) return;

      trackEvent(
        TelemetryEvent.COMPARISON_ABANDONMENT,
        session.access_token,
        {
          comparison_id: comparison.id,
          elapsed_ms: elapsed,
          variants_count: comparison.variants.length,
          last_tab_viewed: activeTabRef.current,
        },
      );
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const activeVariant = comparison.variants.find((v) => v.generation_mode === activeTab) || comparison.variants[0];

  const handleTabChange = async (mode: string) => {
    setActiveTab(mode);
    if (!session?.access_token) return;
    try {
      await handleComparisonAction(
        comparison.id,
        { action: "view", last_mode_viewed: mode },
        { authToken: session.access_token }
      );
    } catch {
      // Background sync, ignore failure
    }
  };

  const handleSelect = async () => {
    markCompleted();
    if (!activeVariant || !session?.access_token) return;
    setIsSubmitting(true);
    try {
      await handleComparisonAction(
        comparison.id,
        {
          action: "select",
          variant_id: activeVariant.id,
          selection_reason: selectionReason || "Looked the best overall",
          not_selected_reason: notSelectedReason,
        },
        { authToken: session.access_token }
      );
      onVariantSelected(activeVariant);
    } catch (err) {
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAbandon = async () => {
    markCompleted();
    if (!session?.access_token) return;
    setIsSubmitting(true);
    try {
      await handleComparisonAction(
        comparison.id,
        {
          action: "abandon",
          not_selected_reason: notSelectedReason || "None of the variants were good enough",
        },
        { authToken: session.access_token }
      );
      onAbandoned();
    } catch (err) {
      console.error(err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const getTabLabel = (mode: string) => {
    switch (mode) {
      case "baseline": return "Baseline";
      case "voice_only": return "Voice Only";
      case "voice_audience": return "Voice + Audience";
      case "performance_optimized": return "Performance Optimized";
      default: return mode;
    }
  };

  if (!activeVariant) return null;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
        {comparison.variants.map((v) => (
          <button
            key={v.id}
            onClick={() => void handleTabChange(v.generation_mode)}
            className={`relative px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              activeTab === v.generation_mode
                ? "bg-blue-500/20 text-blue-300 border border-blue-500/30"
                : "bg-white/5 text-gray-400 hover:bg-white/10 hover:text-white border border-transparent"
            }`}
          >
            {getTabLabel(v.generation_mode)}
            {comparison.recommended_variant_id === v.id && (
              <span className="absolute -top-2 -right-2 w-4 h-4 bg-purple-500 rounded-full flex items-center justify-center shadow-lg" title="AI Recommended">
                <Star className="w-2.5 h-2.5 text-white" />
              </span>
            )}
            {comparison.selected_variant_id === v.id && (
              <span className="absolute -top-2 -right-2 w-4 h-4 bg-emerald-500 rounded-full flex items-center justify-center shadow-lg" title="Creator Selected">
                <CheckCircle className="w-2.5 h-2.5 text-white" />
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="rounded-xl border border-white/10 bg-[#0f1115] p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:justify-between sm:items-start mb-4">
          <div>
            <h3 className="text-lg font-semibold text-white flex items-center gap-2">
              {getTabLabel(activeVariant.generation_mode)} Variant
              {comparison.recommended_variant_id === activeVariant.id && (
                <span className="px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold bg-purple-500/20 text-purple-300 border border-purple-500/30">
                  AI Recommended
                </span>
              )}
              {comparison.selected_variant_id === activeVariant.id && (
                <span className="px-2 py-0.5 rounded text-[10px] uppercase tracking-wider font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  Creator Selected
                </span>
              )}
            </h3>
            <p className="text-sm text-gray-400 mt-1">
              Generated in {activeVariant.generation_duration_ms}ms
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="text-right">
              <p className="text-xs text-gray-500 uppercase tracking-wider">Weighted Score</p>
              <p className="text-lg font-bold text-white">{activeVariant.predicted_weighted_score?.toFixed(1) || "N/A"}</p>
            </div>
          </div>
        </div>

        {comparison.recommended_variant_id === activeVariant.id && (
          <div className="mb-4 p-3 rounded-lg bg-purple-500/10 border border-purple-500/20 flex gap-3">
            <Info className="w-5 h-5 text-purple-400 shrink-0" />
            <div>
              <p className="text-sm font-medium text-purple-200">Why AI recommended this</p>
              <p className="text-xs text-purple-300/70 mt-1">
                {comparison.recommendation_reason || `Highest predicted resonance (${activeVariant.predicted_resonance_score}) and reach (${activeVariant.predicted_reach_score}) for your goal, with ${comparison.recommendation_confidence}% system confidence.`}
              </p>
            </div>
          </div>
        )}

        {comparison.selected_variant_id === activeVariant.id && comparison.selection_reason && (
          <div className="mb-4 p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex gap-3">
            <CheckCircle className="w-5 h-5 text-emerald-400 shrink-0" />
            <div>
              <p className="text-sm font-medium text-emerald-200">Why creator selected this</p>
              <p className="text-xs text-emerald-300/70 mt-1">
                &ldquo;{comparison.selection_reason}&rdquo;
              </p>
            </div>
          </div>
        )}

        <div className="mb-4 p-3 rounded-lg bg-white/5 border border-white/10 flex gap-3">
          {activeVariant.is_baseline_pure ? (
            <CheckCircle className="w-5 h-5 text-emerald-400 shrink-0" />
          ) : (
            <AlertCircle className="w-5 h-5 text-blue-400 shrink-0" />
          )}
          <div>
            <p className="text-sm font-medium text-gray-200">
              {activeVariant.is_baseline_pure ? "Baseline Pure" : "Intelligence Injected"}
            </p>
            <p className="text-xs text-gray-400 mt-1">{activeVariant.baseline_purity_log}</p>
          </div>
        </div>

        <div className="space-y-4 mb-6">
          <div className="p-4 rounded-lg bg-black/40 border border-white/5">
            <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Hook</p>
            <p className="text-sm text-gray-200">{activeVariant.script?.hook}</p>
          </div>
          <div className="p-4 rounded-lg bg-black/40 border border-white/5">
            <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">Body Snippet</p>
            <p className="text-sm text-gray-200 line-clamp-3">{activeVariant.script?.body}</p>
          </div>
        </div>

        {!comparison.selected_variant_id && (
          <div className="space-y-4 border-t border-white/10 pt-5">
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">Why are you selecting this? (Optional)</label>
              <input
                type="text"
                value={selectionReason}
                onChange={(e) => setSelectionReason(e.target.value)}
                placeholder="e.g., The hook feels more natural"
                className="w-full bg-black/50 border border-white/10 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-blue-500/50"
              />
            </div>
            <div className="flex flex-col gap-3 sm:flex-row">
              <button
                onClick={() => void handleSelect()}
                disabled={isSubmitting}
                className="flex-1 bg-blue-600 hover:bg-blue-500 text-white font-medium py-2.5 rounded-lg transition-colors disabled:opacity-50"
              >
                Select & Continue to Studio
              </button>
              <button
                onClick={() => void handleAbandon()}
                disabled={isSubmitting}
                className="px-4 py-2.5 bg-white/5 hover:bg-white/10 text-gray-300 font-medium rounded-lg transition-colors border border-white/10 disabled:opacity-50"
              >
                Abandon All
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
