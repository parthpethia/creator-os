"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Sparkles,
  ShieldCheck,
  Brain,
  TrendingUp,
  TrendingDown,
  Database,
  ChevronRight,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Edit3,
} from "lucide-react";

import { BrandRulesEditor } from "../../../components/dna/brand-rules-editor";
import {
  analyzeCreatorDNA,
  approveDNAProposal,
  dismissDNAProposal,
  getDNAOverview,
  getLatestAudience,
  getLatestDNA,
  listDNAEvidence,
  runDNALearning,
  updateAudiencePersona,
  updateCreatorDNA,
  type AudiencePersonaOut,
  type CreatorPatternOut,
  type CreatorProfileOut,
  type DNAIntelligenceOverview,
  type EvidenceOut,
  type LearningProposalOut,
} from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";
import { buildDnaDashboardSummary } from "../../../lib/dna/view-helpers";

export default function CreatorDnaPage() {
  const { user, session, isLoading } = useUserContext();
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [overview, setOverview] = useState<DNAIntelligenceOverview | null>(null);
  const [audiencePersona, setAudiencePersona] = useState<AudiencePersonaOut | null>(null);
  const [selectedPattern, setSelectedPattern] = useState<CreatorPatternOut | null>(null);
  const [evidenceList, setEvidenceList] = useState<EvidenceOut[]>([]);
  const [showEvidenceModal, setShowEvidenceModal] = useState(false);
  const [showProposalModal, setShowProposalModal] = useState(false);
  const [activeProposal, setActiveProposal] = useState<LearningProposalOut | null>(null);
  const [isLoadingData, setIsLoadingData] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isSavingRules, setIsSavingRules] = useState(false);
  const [isRunningLearning, setIsRunningLearning] = useState(false);
  const [isReanalyzing, setIsReanalyzing] = useState(false);
  const [editingIdentity, setEditingIdentity] = useState(false);
  const [draftTone, setDraftTone] = useState("");
  const [draftHookStyle, setDraftHookStyle] = useState("");
  const [draftPacing, setDraftPacing] = useState("");
  const [editingAudience, setEditingAudience] = useState(false);
  const [draftSophistication, setDraftSophistication] = useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [draftAudiencePainPoints, setDraftAudiencePainPoints] = useState("");

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const loadData = useCallback(async () => {
    if (!userId || !authToken) return;
    setIsLoadingData(true);
    setLoadError(null);
    try {
      const [dnaRes, overviewRes, audienceRes] = await Promise.all([
        getLatestDNA({ userId, authToken }),
        getDNAOverview({ userId, authToken }).catch(() => null),
        getLatestAudience({ userId, authToken }).catch(() => ({ persona: null })),
      ]);

      setProfile(dnaRes.profile ?? null);
      setOverview(overviewRes);
      setAudiencePersona(audienceRes?.persona ?? overviewRes?.audience_hypothesis ?? null);

      if (dnaRes.profile) {
        setDraftTone(dnaRes.profile.tone || "");
        setDraftHookStyle(dnaRes.profile.hook_style || "");
        setDraftPacing(dnaRes.profile.pacing || "");
      }
      const persona = audienceRes?.persona ?? overviewRes?.audience_hypothesis ?? null;
      if (persona) {
        setDraftSophistication(persona.sophistication_level || "intermediate");
        setDraftAudiencePainPoints((persona.pain_points || []).join(", "));
      }

      if (overviewRes?.learning_proposals && overviewRes.learning_proposals.length > 0) {
        setActiveProposal(overviewRes.learning_proposals[0]);
      } else {
        setActiveProposal(null);
      }
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Failed to load Creator DNA from the server.");
    } finally {
      setIsLoadingData(false);
    }
  }, [authToken, userId]);

  useEffect(() => {
    if (isLoading || !userId || !authToken) return;
    void loadData();
  }, [authToken, isLoading, loadData, userId]);

  const summary = useMemo(() => buildDnaDashboardSummary(profile, overview), [profile, overview]);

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

  const handleSaveIdentityEdits = async () => {
    if (!userId || !authToken) return;
    setIsSavingRules(true);
    setLoadError(null);
    try {
      const updated = await updateCreatorDNA(
        {
          tone: draftTone.trim() || undefined,
          hook_style: draftHookStyle.trim() || undefined,
          pacing: draftPacing.trim() || undefined,
        },
        { userId, authToken },
      );
      setProfile(updated);
      setEditingIdentity(false);
      await loadData();
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Failed to save creator preferences.");
    } finally {
      setIsSavingRules(false);
    }
  };

  const handleConfirmAudience = async () => {
    if (!userId || !authToken) return;
    setLoadError(null);
    try {
      const painPoints = draftAudiencePainPoints
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
      const updated = await updateAudiencePersona(
        {
          sophistication_level: draftSophistication,
          pain_points: painPoints.length > 0 ? painPoints : undefined,
        },
        { userId, authToken },
      );
      setAudiencePersona(updated);
      setEditingAudience(false);
      await loadData();
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Failed to update audience hypothesis.");
    }
  };

  const handleReanalyzeDna = async () => {
    if (!userId || !authToken) return;
    setIsReanalyzing(true);
    setLoadError(null);
    try {
      const res = await analyzeCreatorDNA({ refresh: true }, { userId, authToken });
      setProfile(res.profile);
      await loadData();
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Failed to analyze Creator DNA.");
    } finally {
      setIsReanalyzing(false);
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
      setLoadError("Unable to approve learning proposal.");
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
      setLoadError("Unable to dismiss learning proposal.");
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
      const matched = evs.filter(
        (e) =>
          pattern.evidence_ids?.includes(e.id) ||
          pattern.source_content_ids?.includes(e.source_id) ||
          e.metadata?.features?.hook_type?.toLowerCase() === pattern.pattern_key.split(":")[1]?.toLowerCase() ||
          e.metadata?.features?.topic?.toLowerCase() === pattern.pattern_key.split(":")[1]?.toLowerCase(),
      );
      setEvidenceList(matched.length > 0 ? matched : evs.slice(0, 8));
    } catch {
      setEvidenceList([]);
    }
  };

  const workingPatterns = overview?.working_patterns || [];
  const weakPatterns = overview?.weak_patterns || [];
  const evidenceCount = overview?.total_evidence_count || 0;

  if (!isLoading && !isLoadingData && !summary.hasProfile) {
    return (
      <div className="space-y-6">
        <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-8 text-center">
          <Brain className="mx-auto h-10 w-10 text-cyan-300" />
          <h1 className="mt-4 text-2xl font-bold text-white">No Creator DNA Profile Yet</h1>
          <p className="mx-auto mt-2 max-w-xl text-sm text-slate-300">
            {summary.confidenceExplanation}
          </p>
          {loadError ? <p className="mt-3 text-xs text-rose-300">{loadError}</p> : null}
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/dashboard/upload-scripts"
              className="rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
            >
              Upload Scripts or YouTube Links
            </Link>
            <button
              type="button"
              onClick={() => void handleReanalyzeDna()}
              disabled={isReanalyzing || !authToken}
              className="rounded-xl border border-white/15 bg-slate-900/80 px-5 py-2.5 text-sm font-semibold text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
            >
              {isReanalyzing ? "Checking Corpus..." : "Run DNA Analysis Now"}
            </button>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="flex h-2 w-2 rounded-full bg-cyan-400" />
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-300">
                Creator DNA Profile v{summary.profileVersion}
              </p>
              <span className="rounded-full border border-white/10 bg-slate-900/70 px-2.5 py-0.5 text-[11px] text-slate-300">
                {summary.analysisModeLabel}
              </span>
            </div>
            <h1 className="mt-2 text-3xl font-extrabold text-white md:text-4xl">What CreatorOS Understands About You</h1>
            <p className="mt-2 max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
              {summary.confidenceExplanation}
            </p>
          </div>

          <div className="flex flex-col items-start sm:items-end gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void handleReanalyzeDna()}
                disabled={isReanalyzing}
                className="flex items-center gap-1.5 rounded-xl border border-white/15 bg-slate-900/80 px-3.5 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${isReanalyzing ? "animate-spin text-cyan-400" : ""}`} />
                <span>{isReanalyzing ? "Refreshing..." : "Refresh DNA"}</span>
              </button>
              <button
                type="button"
                onClick={handleRunLearning}
                disabled={isRunningLearning}
                className="flex items-center gap-1.5 rounded-xl border border-white/15 bg-slate-900/80 px-3.5 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
              >
                <Sparkles className={`h-3.5 w-3.5 ${isRunningLearning ? "animate-pulse text-cyan-400" : ""}`} />
                <span>{isRunningLearning ? "Learning..." : "Sync & Learn"}</span>
              </button>

              <div className="rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-2 text-right">
                <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-300">
                  Evidence Confidence ({summary.confidenceLabel})
                </span>
                <p className="text-2xl font-black text-emerald-200">
                  {summary.confidenceScore !== null ? `${summary.confidenceScore}%` : "N/A"}
                </p>
                <p className="text-[10px] text-slate-400">
                  {evidenceCount} performance evidence records
                </p>
              </div>
            </div>
          </div>
        </div>

        {loadError ? (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{loadError}</span>
          </div>
        ) : null}

        {/* Live Proposal Banner */}
        {activeProposal ? (
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-cyan-400/40 bg-cyan-950/40 p-4 text-xs text-cyan-200 shadow-lg">
            <div className="flex items-center gap-3">
              <Sparkles className="h-5 w-5 shrink-0 text-cyan-400 animate-pulse" />
              <div>
                <p className="font-bold text-white text-sm">What CreatorOS Learned Recently</p>
                <p className="mt-0.5 text-slate-300">{activeProposal.proposal_text}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setShowProposalModal(true)}
              className="rounded-xl bg-cyan-400 px-4 py-2 font-bold text-slate-950 transition hover:bg-cyan-300 shadow"
            >
              Review &amp; Confirm
            </button>
          </div>
        ) : null}
      </section>

      {/* CORE IDENTITY & FORMAT SEPARATION */}
      <section className="rounded-3xl border border-white/15 bg-gradient-to-br from-slate-900/90 via-slate-950 to-indigo-950/20 p-6 md:p-8 shadow-2xl space-y-6">
        <div className="border-b border-white/10 pb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold uppercase tracking-wider text-white">
              Communication Style &amp; Creative Identity
            </h2>
            <p className="text-xs text-slate-400">
              Your manual edits are preserved as confirmed creator preferences across future analyses.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setEditingIdentity((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            <Edit3 className="h-3.5 w-3.5" />
            <span>{editingIdentity ? "Cancel Edit" : "Edit Identity"}</span>
          </button>
        </div>

        {editingIdentity ? (
          <div className="grid gap-4 rounded-2xl border border-cyan-400/30 bg-slate-900/80 p-4 md:grid-cols-3">
            <div>
              <label className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Tone</label>
              <input
                value={draftTone}
                onChange={(e) => setDraftTone(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Hook Style</label>
              <input
                value={draftHookStyle}
                onChange={(e) => setDraftHookStyle(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Pacing</label>
              <input
                value={draftPacing}
                onChange={(e) => setDraftPacing(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white"
              />
            </div>
            <div className="md:col-span-3 flex justify-end">
              <button
                type="button"
                onClick={() => void handleSaveIdentityEdits()}
                disabled={isSavingRules}
                className="rounded-xl bg-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-50"
              >
                {isSavingRules ? "Saving..." : "Confirm & Save Preferences"}
              </button>
            </div>
          </div>
        ) : null}

        <div className="grid gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Communication Voice &amp; Pacing</p>
            <p className="text-sm font-semibold text-white">{summary.tone || "Insufficient evidence"}</p>
            <p className="text-xs text-slate-400 leading-relaxed">
              Pacing: {summary.pacing || "Not enough samples to determine pacing"}
            </p>
            {summary.ctaStyle ? (
              <p className="text-xs text-slate-400">CTA Style: {summary.ctaStyle}</p>
            ) : null}
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-300">Hook &amp; Structure Patterns</p>
            <p className="text-sm font-semibold text-white">{summary.hookStyle || "Insufficient evidence"}</p>
            {summary.hookPatterns.length > 0 ? (
              <p className="text-xs text-slate-400 leading-relaxed">
                Observed patterns: {summary.hookPatterns.join(", ")}
              </p>
            ) : null}
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">Recurring Themes &amp; Pillars</p>
            {summary.pillars.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {summary.pillars.map((pillar) => (
                  <span
                    key={pillar}
                    className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-200"
                  >
                    {pillar}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">Upload more scripts to surface clear topic pillars.</p>
            )}
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-amber-300">Strengths &amp; Growth Experiments</p>
            {summary.strengths.length > 0 ? (
              <div className="space-y-1.5 text-xs text-slate-300">
                {summary.strengths.map((s, idx) => (
                  <p key={idx} className="flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    {s}
                  </p>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-400">Strengths appear after analyzing your uploaded scripts.</p>
            )}
            {summary.opportunities.length > 0 ? (
              <div className="border-t border-white/10 pt-2 space-y-1 text-xs text-slate-400">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Opportunities</p>
                {summary.opportunities.map((opp, idx) => (
                  <p key={idx}>• {opp}</p>
                ))}
              </div>
            ) : null}
          </div>
        </div>

        {/* FORMAT-SPECIFIC DNA BREAKDOWN */}
        <div className="grid gap-4 md:grid-cols-3 pt-2">
          <div className="rounded-2xl border border-white/10 bg-slate-900/50 p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-cyan-300">Short-Form Identity</p>
            {summary.formatDna.shortForm ? (
              <div className="mt-2 space-y-1 text-xs text-slate-300">
                <p>{summary.formatDna.shortForm.summary || "Short-form style detected"}</p>
                {summary.formatDna.shortForm.sample_count !== undefined ? (
                  <p className="text-[11px] text-slate-400">
                    Samples: {summary.formatDna.shortForm.sample_count}
                  </p>
                ) : null}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">No short-form scripts analyzed yet.</p>
            )}
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-900/50 p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-300">Long-Form Identity</p>
            {summary.formatDna.longForm ? (
              <div className="mt-2 space-y-1 text-xs text-slate-300">
                <p>{summary.formatDna.longForm.summary || "Long-form structure detected"}</p>
                {summary.formatDna.longForm.sample_count !== undefined ? (
                  <p className="text-[11px] text-slate-400">
                    Samples: {summary.formatDna.longForm.sample_count}
                  </p>
                ) : null}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">No long-form scripts analyzed yet.</p>
            )}
          </div>

          <div className="rounded-2xl border border-white/10 bg-slate-900/50 p-4">
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">Point of View (POV)</p>
            {summary.formatDna.pov ? (
              <div className="mt-2 space-y-1 text-xs text-slate-300">
                <p className="capitalize">
                  Dominant POV: {(summary.formatDna.pov.dominant_pov || "unknown").replace(/_/g, " ")}
                </p>
                {summary.formatDna.pov.narrative_use ? (
                  <p className="text-[11px] text-slate-400">{summary.formatDna.pov.narrative_use}</p>
                ) : null}
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">No POV patterns extracted yet.</p>
            )}
          </div>
        </div>
      </section>

      {/* AUDIENCE HYPOTHESIS */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold uppercase tracking-wider text-white">Audience Understanding</h2>
              <span className="rounded-full border border-amber-400/30 bg-amber-400/10 px-2.5 py-0.5 text-[10px] font-semibold text-amber-200">
                {audiencePersona?.is_hypothesis !== false ? "Inferred Hypothesis" : "Creator Confirmed"}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Inferred from messaging patterns in your content — review and correct anytime so recommendations match your real audience.
            </p>
          </div>
          {audiencePersona ? (
            <button
              type="button"
              onClick={() => setEditingAudience((prev) => !prev)}
              className="rounded-xl border border-white/15 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
            >
              {editingAudience ? "Cancel" : "Review / Correct"}
            </button>
          ) : null}
        </div>

        {editingAudience && audiencePersona ? (
          <div className="grid gap-4 rounded-2xl border border-amber-400/30 bg-slate-900/70 p-4 md:grid-cols-2">
            <div>
              <label className="text-[11px] font-bold uppercase tracking-wider text-amber-300">Sophistication Level</label>
              <select
                value={draftSophistication}
                onChange={(e) => setDraftSophistication(e.target.value as "beginner" | "intermediate" | "advanced")}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] font-bold uppercase tracking-wider text-amber-300">
                Core Pain Points (comma-separated)
              </label>
              <input
                value={draftAudiencePainPoints}
                onChange={(e) => setDraftAudiencePainPoints(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white"
              />
            </div>
            <div className="md:col-span-2 flex justify-end">
              <button
                type="button"
                onClick={() => void handleConfirmAudience()}
                className="rounded-xl bg-amber-300 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-amber-200"
              >
                Confirm Audience Hypothesis
              </button>
            </div>
          </div>
        ) : audiencePersona ? (
          <div className="grid gap-4 md:grid-cols-3 text-xs">
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
              <p className="text-[10px] uppercase tracking-wider text-slate-400">Audience Level</p>
              <p className="mt-1 font-semibold capitalize text-white">{audiencePersona.sophistication_level}</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
              <p className="text-[10px] uppercase tracking-wider text-slate-400">Likely Pain Points</p>
              <p className="mt-1 text-slate-200">
                {audiencePersona.pain_points?.length ? audiencePersona.pain_points.join(" · ") : "Not enough signal yet"}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
              <p className="text-[10px] uppercase tracking-wider text-slate-400">Resonance Drivers</p>
              <p className="mt-1 text-slate-200">
                {audiencePersona.emotional_drivers?.length ? audiencePersona.emotional_drivers.join(", ") : "Unclear"}
              </p>
            </div>
          </div>
        ) : (
          <p className="text-xs text-slate-500">No audience hypothesis formed yet.</p>
        )}
      </section>

      {/* INTELLIGENCE LAYERS: WHAT'S WORKING & WHAT'S WEAK */}
      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-3xl border border-emerald-500/20 bg-gradient-to-br from-slate-950 via-slate-900 to-emerald-950/20 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-5 w-5 text-emerald-400" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-emerald-300">
                What&apos;s Working (Performance Evidence)
              </h2>
            </div>
            <span className="text-xs text-slate-400">{workingPatterns.length} Patterns</span>
          </div>

          {workingPatterns.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              <Database className="h-8 w-8 mx-auto mb-2 text-slate-600" />
              <p>No performance-backed winning patterns yet.</p>
              <p className="mt-1 text-slate-500">Connect analytics or log published performance to track evidence.</p>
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
                        {pat.observation_count} samples
                      </span>
                      <span className="rounded-md bg-cyan-500/10 px-2 py-0.5 text-[10px] font-medium text-cyan-300">
                        {pat.status}
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-white group-hover:text-cyan-200">{pat.statement}</p>
                  </div>
                  <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-emerald-400 transition" />
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-3xl border border-rose-500/20 bg-gradient-to-br from-slate-950 via-slate-900 to-rose-950/20 p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div className="flex items-center gap-2">
              <TrendingDown className="h-5 w-5 text-rose-400" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-rose-300">
                What&apos;s Weak (Guardrails)
              </h2>
            </div>
            <span className="text-xs text-slate-400">{weakPatterns.length} Patterns</span>
          </div>

          {weakPatterns.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              <ShieldCheck className="h-8 w-8 mx-auto mb-2 text-slate-600" />
              <p>No systemic underperforming patterns detected yet.</p>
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
                        {pat.observation_count} samples
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-slate-300 group-hover:text-rose-200">{pat.statement}</p>
                  </div>
                  <ChevronRight className="h-4 w-4 text-slate-500 group-hover:text-rose-400 transition" />
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* BRAND RULES EDITOR */}
      <BrandRulesEditor
        key={profile ? `${profile.id}-v${profile.profile_version ?? 0}` : "empty-rules"}
        initialBrandRules={summary.brandRules}
        initialAvoidWords={summary.avoidWords}
        initialPreferredWords={summary.preferredWords}
        onSave={handleSaveRules}
        isSaving={isSavingRules}
      />

      {/* EVIDENCE DRILL-DOWN MODAL */}
      {showEvidenceModal && selectedPattern ? (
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
                <p className="text-lg font-extrabold text-white">{selectedPattern.observation_count}</p>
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
                Supporting Observations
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
                        Metric: {ev.metric} · Value: {ev.metric_value?.toLocaleString()} · Baseline: {ev.baseline_value?.toLocaleString()}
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
      ) : null}

      {/* LEARNING PROPOSAL REVIEW MODAL */}
      {showProposalModal && activeProposal ? (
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
                CreatorOS never silently overwrites your explicit creative preferences.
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
      ) : null}
    </div>
  );
}
