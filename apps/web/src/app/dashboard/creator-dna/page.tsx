"use client";

import Link from "next/link";
import React, { useEffect, useState } from "react";
import {
  Sparkles,
  ShieldCheck,
  Brain,
  CheckCircle2,
  XCircle,
  Clock,
  History,
  AlertCircle,
  ArrowUpRight,
  TrendingUp,
  TrendingDown,
  Layers,
  Database,
  ExternalLink,
  ChevronRight,
  RefreshCw,
} from "lucide-react";

import { BrandRulesEditor } from "../../../components/dna/brand-rules-editor";
import {
  getLatestDNA,
  updateCreatorDNA,
  getDNAOverview,
  approveDNAProposal,
  dismissDNAProposal,
  runDNALearning,
  listDNAEvidence,
  type CreatorProfileOut,
  type DNAIntelligenceOverview,
  type CreatorPatternOut,
  type LearningProposalOut,
  type EvidenceOut,
} from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";

export default function CreatorDnaPage() {
  const { user, session, isLoading } = useUserContext();
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [overview, setOverview] = useState<DNAIntelligenceOverview | null>(null);
  const [selectedPattern, setSelectedPattern] = useState<CreatorPatternOut | null>(null);
  const [evidenceList, setEvidenceList] = useState<EvidenceOut[]>([]);
  const [showEvidenceModal, setShowEvidenceModal] = useState(false);
  const [showProposalModal, setShowProposalModal] = useState(false);
  const [activeProposal, setActiveProposal] = useState<LearningProposalOut | null>(null);
  const [isSavingRules, setIsSavingRules] = useState(false);
  const [isRunningLearning, setIsRunningLearning] = useState(false);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const loadData = async () => {
    if (!userId || !authToken) return;

    try {
      const [dnaRes, overviewRes] = await Promise.all([
        getLatestDNA({ userId, authToken }),
        getDNAOverview({ userId, authToken }).catch(() => null),
      ]);

      if (dnaRes.profile) {
        setProfile(dnaRes.profile);
      }
      if (overviewRes) {
        setOverview(overviewRes);
        if (overviewRes.learning_proposals && overviewRes.learning_proposals.length > 0) {
          setActiveProposal(overviewRes.learning_proposals[0]);
        } else {
          setActiveProposal(null);
        }
      }
    } catch {
      // Fallback state
    }
  };

  useEffect(() => {
    if (isLoading || !userId || !authToken) return;
    void loadData();
  }, [authToken, isLoading, userId]);

  const handleSaveRules = async (data: {
    brand_rules: string[];
    avoid_words: string[];
    preferred_words: string[];
  }) => {
    if (!userId || !authToken) return;
    setIsSavingRules(true);
    try {
      const updated = await updateCreatorDNA(data, { userId, authToken });
      setProfile(updated);
      await loadData();
    } finally {
      setIsSavingRules(false);
    }
  };

  const handleApproveProposal = async () => {
    if (!activeProposal || !userId || !authToken) return;
    try {
      await approveDNAProposal(activeProposal.id, { userId, authToken });
      setShowProposalModal(false);
      setActiveProposal(null);
      await loadData();
    } catch {
      // Handle error
    }
  };

  const handleDismissProposal = async () => {
    if (!activeProposal || !userId || !authToken) return;
    try {
      await dismissDNAProposal(activeProposal.id, { userId, authToken });
      setShowProposalModal(false);
      setActiveProposal(null);
      await loadData();
    } catch {
      // Handle error
    }
  };

  const handleRunLearning = async () => {
    if (!userId || !authToken) return;
    setIsRunningLearning(true);
    try {
      await runDNALearning({ userId, authToken });
      await loadData();
    } finally {
      setIsRunningLearning(false);
    }
  };

  const handleDrilldownPattern = async (pattern: CreatorPatternOut) => {
    setSelectedPattern(pattern);
    setShowEvidenceModal(true);
    if (!userId || !authToken) return;
    try {
      const evs = await listDNAEvidence(undefined, { userId, authToken });
      const matched = evs.filter((e) =>
        pattern.evidence_ids?.includes(e.id) ||
        pattern.source_content_ids?.includes(e.source_id) ||
        e.metadata?.features?.hook_type?.toLowerCase() === pattern.pattern_key.split(":")[1]?.toLowerCase() ||
        e.metadata?.features?.topic?.toLowerCase() === pattern.pattern_key.split(":")[1]?.toLowerCase()
      );
      setEvidenceList(matched.length > 0 ? matched : evs.slice(0, 8));
    } catch {
      setEvidenceList([]);
    }
  };

  const voiceTone = profile?.tone || "Direct, Conversational, Analytical";
  const contentPillars =
    profile?.content_pillars && profile.content_pillars.length > 0
      ? profile.content_pillars
      : ["AI & Coding Tools", "Developer Productivity", "Engineering Career Strategy"];
  const brandRules = profile?.brand_rules && profile.brand_rules.length > 0
    ? profile.brand_rules
    : ["Use practical examples within first 15s", "Keep opening hooks concise (< 12 words)"];
  const avoidWords = profile?.avoid_words && profile.avoid_words.length > 0
    ? profile.avoid_words
    : ["guys", "game-changer", "hustle", "passive income"];

  const workingPatterns = overview?.working_patterns || [];
  const weakPatterns = overview?.weak_patterns || [];
  const evidenceCount = overview?.total_evidence_count || 0;

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-2 w-2 rounded-full bg-cyan-400" />
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-300">
                Creator Intelligence System v2
              </p>
            </div>
            <h1 className="mt-2 text-3xl font-extrabold text-white md:text-4xl">Creator DNA</h1>
            <p className="mt-2 max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
              Your closed-loop intelligence engine. Learns continuously from real platform performance, extracts deterministic evidence, and feeds personalized recommendations into Idea Lab.
            </p>
          </div>

          <div className="flex flex-col items-start sm:items-end gap-2">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleRunLearning}
                disabled={isRunningLearning}
                className="flex items-center gap-1.5 rounded-xl border border-white/15 bg-slate-900/80 px-3.5 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isRunningLearning ? "animate-spin text-cyan-400" : ""}`} />
                <span>{isRunningLearning ? "Analyzing..." : "Sync & Learn"}</span>
              </button>

              <div className="rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-2 text-right">
                <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-300">
                  Confidence Score
                </span>
                <p className="text-2xl font-black text-emerald-200">
                  {overview?.dna_confidence_score || profile?.confidence_score || 85}%
                </p>
                <p className="text-[10px] text-slate-400">
                  {evidenceCount} verified evidence records
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Live Proposal Banner */}
        {activeProposal && (
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-cyan-400/40 bg-cyan-950/40 p-4 text-xs text-cyan-200 shadow-lg">
            <div className="flex items-center gap-3">
              <Sparkles className="h-5 w-5 shrink-0 text-cyan-400 animate-pulse" />
              <div>
                <p className="font-bold text-white text-sm">New Strategic Learning Proposal</p>
                <p className="mt-0.5 text-slate-300">{activeProposal.proposal_text}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setShowProposalModal(true)}
              className="rounded-xl bg-cyan-400 px-4 py-2 font-bold text-slate-950 transition hover:bg-cyan-300 shadow"
            >
              Review DNA Update
            </button>
          </div>
        )}
      </section>

      {/* INTELLIGENCE LAYERS: WHAT'S WORKING & WHAT'S WEAK */}
      <div className="grid gap-6 md:grid-cols-2">
        {/* WHAT'S WORKING */}
        <section className="rounded-3xl border border-emerald-500/20 bg-gradient-to-br from-slate-950 via-slate-900 to-emerald-950/20 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-5 w-5 text-emerald-400" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">
                What&apos;s Working (Positive Evidence)
              </h2>
            </div>
            <span className="text-xs text-slate-400">{workingPatterns.length} Patterns</span>
          </div>

          {workingPatterns.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              <Database className="h-8 w-8 mx-auto mb-2 text-slate-600" />
              <p>No winning patterns established yet.</p>
              <p className="mt-1 text-slate-500">Sync social performance to extract evidence.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {workingPatterns.map((pat) => (
                <div
                  key={pat.id}
                  onClick={() => handleDrilldownPattern(pat)}
                  className="group flex items-center justify-between rounded-2xl border border-white/10 bg-slate-900/80 p-4 transition hover:border-emerald-400/40 hover:bg-slate-800/80 cursor-pointer"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                        {pat.pattern_type}
                      </span>
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
                        {pat.observation_count} videos
                      </span>
                      <span className="rounded-md bg-cyan-500/10 px-2 py-0.5 text-[10px] font-medium text-cyan-300">
                        {pat.status}
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-white group-hover:text-cyan-200">
                      {pat.statement}
                    </p>
                  </div>
                  <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-emerald-400 transition" />
                </div>
              ))}
            </div>
          )}
        </section>

        {/* WHAT'S WEAK */}
        <section className="rounded-3xl border border-rose-500/20 bg-gradient-to-br from-slate-950 via-slate-900 to-rose-950/20 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div className="flex items-center gap-2">
              <TrendingDown className="h-5 w-5 text-rose-400" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-rose-300">
                What&apos;s Weak (Guardrails &amp; Negative Evidence)
              </h2>
            </div>
            <span className="text-xs text-slate-400">{weakPatterns.length} Patterns</span>
          </div>

          {weakPatterns.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              <ShieldCheck className="h-8 w-8 mx-auto mb-2 text-slate-600" />
              <p>No systemic negative patterns detected.</p>
              <p className="mt-1 text-slate-500">Underperforming content is tracked to protect recommendations.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {weakPatterns.map((pat) => (
                <div
                  key={pat.id}
                  onClick={() => handleDrilldownPattern(pat)}
                  className="group flex items-center justify-between rounded-2xl border border-white/10 bg-slate-900/80 p-4 transition hover:border-rose-400/40 hover:bg-slate-800/80 cursor-pointer"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-rose-500/20 px-2 py-0.5 text-[10px] font-bold text-rose-300">
                        {pat.pattern_type}
                      </span>
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
                        {pat.observation_count} videos
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-slate-300 group-hover:text-rose-200">
                      {pat.statement}
                    </p>
                  </div>
                  <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-rose-400 transition" />
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* CORE DNA ASSET CARD */}
      <section className="rounded-3xl border border-white/15 bg-gradient-to-br from-slate-900/90 via-slate-950 to-indigo-950/20 p-6 md:p-8 shadow-2xl space-y-6">
        <div className="border-b border-white/10 pb-4 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold uppercase tracking-wider text-white">
              DECLARED IDENTITY &amp; CORE STRATEGY
            </h2>
            <p className="text-xs text-slate-400">Explicit creator preferences and active editorial guidelines.</p>
          </div>
          <span className="text-xs font-semibold text-cyan-300">
            Profile Version: v{overview?.profile_version || profile?.profile_version || 1}
          </span>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {/* Voice */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">VOICE &amp; PACING</p>
            <p className="text-sm font-semibold text-white">{voiceTone}</p>
            <p className="text-xs text-slate-400 leading-relaxed">
              Pacing: {profile?.pacing || "Fast opening (0-3s), dense tactical middle, clear singular takeaway."}
            </p>
          </div>

          {/* Hook DNA */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-300">HOOK DNA</p>
            <p className="text-sm font-semibold text-white">
              {profile?.hook_style || "Curiosity gap, contrarian statements, questions"}
            </p>
            <p className="text-xs text-slate-400 leading-relaxed">
              Patterns: {profile?.hook_style_patterns?.join(", ") || "Problem interrupt, Statistic"}
            </p>
          </div>

          {/* Content Pillars */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">CONTENT PILLARS</p>
            <div className="flex flex-wrap gap-2">
              {contentPillars.map((pillar) => (
                <span
                  key={pillar}
                  className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-200"
                >
                  {pillar}
                </span>
              ))}
            </div>
          </div>

          {/* Strategic Strengths */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-amber-300">ACTIVE STRATEGY</p>
            <div className="space-y-1.5 text-xs text-slate-300">
              {(profile?.strategic_strengths || [
                "Practical breakdowns over theory",
                "Question-based retention hooks",
              ]).map((s, idx) => (
                <p key={idx} className="flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                  {s}
                </p>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* BRAND RULES EDITOR */}
      <BrandRulesEditor
        initialBrandRules={brandRules}
        initialAvoidWords={avoidWords}
        initialPreferredWords={profile?.preferred_words || []}
        onSave={handleSaveRules}
        isSaving={isSavingRules}
      />

      {/* EVIDENCE DRILL-DOWN MODAL */}
      {showEvidenceModal && selectedPattern && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-2xl rounded-3xl border border-white/20 bg-slate-900 p-6 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-cyan-300">
                  EVIDENCE DRILL-DOWN
                </span>
                <h3 className="text-lg font-bold text-white">{selectedPattern.statement}</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowEvidenceModal(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="rounded-xl border border-white/10 bg-slate-950 p-3">
                <p className="text-[10px] text-slate-400">Sample Size</p>
                <p className="text-lg font-extrabold text-white">{selectedPattern.observation_count} Videos</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-950 p-3">
                <p className="text-[10px] text-slate-400">Relative Delta</p>
                <p className="text-lg font-extrabold text-emerald-300">{selectedPattern.strength}x</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-950 p-3">
                <p className="text-[10px] text-slate-400">Confidence</p>
                <p className="text-lg font-extrabold text-cyan-300">
                  {Math.round(selectedPattern.confidence * 100)}%
                </p>
              </div>
            </div>

            <div className="space-y-2">
              <p className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                Supporting Content Observations
              </p>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {evidenceList.map((ev, i) => (
                  <div
                    key={ev.id || i}
                    className="flex items-center justify-between rounded-xl border border-white/5 bg-slate-950 p-3 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-white">
                        {ev.metadata?.title || `Content Item #${i + 1}`}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        Metric: {ev.metric} &middot; Value: {ev.metric_value?.toLocaleString()} &middot; Baseline: {ev.baseline_value?.toLocaleString()}
                      </p>
                    </div>
                    <span className="rounded-md bg-emerald-400/10 px-2 py-1 font-bold text-emerald-300 text-[11px]">
                      {ev.relative_delta > 0 ? `+${Math.round(ev.relative_delta * 100)}%` : `${Math.round(ev.relative_delta * 100)}%`}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setShowEvidenceModal(false)}
                className="rounded-xl bg-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/20"
              >
                Close Drill-Down
              </button>
            </div>
          </div>
        </div>
      )}

      {/* LEARNING PROPOSAL REVIEW MODAL */}
      {showProposalModal && activeProposal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-3xl border border-cyan-400/30 bg-slate-900 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2">
                <Brain className="h-5 w-5 text-cyan-400" />
                <h3 className="text-base font-bold text-white">Approve Creator DNA Update</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowProposalModal(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs leading-relaxed">
              <div className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 p-3 text-cyan-200">
                <p className="font-semibold text-white">What CreatorOS Detected:</p>
                <p className="mt-1 text-slate-300">{activeProposal.proposal_text}</p>
              </div>

              <div className="rounded-xl border border-white/10 bg-slate-950 p-4 space-y-2">
                <p className="font-semibold text-slate-300">Suggested Strategy Adjustment:</p>
                <p className="text-slate-200">{activeProposal.suggested_action}</p>
              </div>

              <p className="text-[11px] text-slate-400">
                CreatorOS never silently mutates your identity. You have complete strategic authority over your DNA evolution.
              </p>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={handleDismissProposal}
                className="rounded-xl border border-white/10 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-white/5"
              >
                Dismiss
              </button>
              <button
                type="button"
                onClick={handleApproveProposal}
                className="rounded-xl bg-cyan-400 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-300 shadow"
              >
                Approve DNA Update
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
