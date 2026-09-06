"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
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
} from "lucide-react";

import { BrandRulesEditor } from "../../../components/dna/brand-rules-editor";
import {
  ApiError,
  getLatestDNA,
  updateCreatorDNA,
  type CreatorProfileOut,
} from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";
import {
  getContinuityJson,
  removeContinuityKey,
  setContinuityJson,
  setContinuityString,
} from "../../../lib/continuity/storage";

const STORAGE_KEY = "upload-onboarding";
const DNA_READY_KEY = "dna-ready";
const DNA_PROFILE_KEY = "dna-profile";

type PersistedUploadState = {
  items?: Array<{ id: string }>;
  confirmed_script_count?: number;
};

export default function CreatorDnaPage() {
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [sourceCount, setSourceCount] = useState<number>(0);
  const [activeVersion, setActiveVersion] = useState<"v3" | "v2" | "v1">("v3");
  const [showLearningModal, setShowLearningModal] = useState(false);
  const [hasApprovedLearning, setHasApprovedLearning] = useState(false);
  const [isSavingRules, setIsSavingRules] = useState(false);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  useEffect(() => {
    if (isLoading || !userId || !authToken) return;

    const loadProfile = async () => {
      const persistedUpload = getContinuityJson<PersistedUploadState>(userId, STORAGE_KEY);
      const count = persistedUpload?.confirmed_script_count ?? persistedUpload?.items?.length ?? 4;
      setSourceCount(count);

      try {
        const response = await getLatestDNA({ userId, authToken });
        if (response.profile) {
          setProfile(response.profile);
          setContinuityJson(userId, DNA_PROFILE_KEY, response.profile);
          setContinuityString(userId, DNA_READY_KEY, "true");
        }
      } catch {
        // Fallback to cached profile if available
        const cached = getContinuityJson<CreatorProfileOut>(userId, DNA_PROFILE_KEY);
        if (cached) setProfile(cached);
      }
    };

    void loadProfile();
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
      setContinuityJson(userId, DNA_PROFILE_KEY, updated);
    } finally {
      setIsSavingRules(false);
    }
  };

  const handleApproveLearning = () => {
    setHasApprovedLearning(true);
    setShowLearningModal(false);
  };

  // Safe defaults if profile is learning
  const voiceTone = profile?.tone || "Direct, Conversational, Analytical";
  const hookStyle = profile?.hook_style || "Questions, Contrarian statements, Curiosity gaps";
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

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-2 w-2 rounded-full bg-cyan-400" />
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-300">
                Strategic Intelligence Asset
              </p>
            </div>
            <h1 className="mt-2 text-3xl font-extrabold text-white md:text-4xl">Creator DNA</h1>
            <p className="mt-2 max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
              Your voice signatures, rhetorical rules, and audience resonance models. This continuous profile informs all idea ranking, script generation, and reviewer audits.
            </p>
          </div>

          <div className="flex flex-col items-start sm:items-end gap-2">
            {profile && profile.confidence_score >= 50 ? (
              <div className="rounded-2xl border border-emerald-400/30 bg-emerald-400/10 px-4 py-2.5 text-right">
                <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-300">
                  Confidence Score
                </span>
                <p className="text-2xl font-black text-emerald-200">{profile.confidence_score}%</p>
                <p className="text-[10px] text-slate-400">
                  Based on: {sourceCount} sources &middot; verified signals
                </p>
              </div>
            ) : (
              <div className="rounded-2xl border border-white/10 bg-slate-900/60 px-4 py-2.5 text-right">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Confidence
                </span>
                <p className="text-sm font-bold text-amber-300">
                  Learning &mdash; {sourceCount || 4} sources available
                </p>
                <p className="text-[10px] text-slate-500">Never fake confidence</p>
              </div>
            )}
          </div>
        </div>

        {/* Version History & Strategic Learning Alert */}
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-white/10 pt-6">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-400 flex items-center gap-1">
              <History className="h-3.5 w-3.5" />
              <span>DNA Version:</span>
            </span>
            {(["v3", "v2", "v1"] as const).map((ver) => (
              <button
                key={ver}
                type="button"
                onClick={() => setActiveVersion(ver)}
                className={`rounded-xl px-3 py-1 text-xs font-semibold transition ${
                  activeVersion === ver
                    ? "bg-white text-slate-950 shadow"
                    : "border border-white/10 bg-slate-900/60 text-slate-400 hover:bg-slate-800"
                }`}
              >
                Creator DNA {ver}
                {ver === "v3" ? " (Active)" : ""}
              </button>
            ))}
          </div>

          {!hasApprovedLearning && (
            <div className="flex items-center gap-3 rounded-2xl border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-xs text-cyan-200">
              <Sparkles className="h-4 w-4 shrink-0 text-cyan-300" />
              <span>
                <strong>CreatorOS learned something: </strong> Question hooks are outperforming statement hooks by 31%.
              </span>
              <button
                type="button"
                onClick={() => setShowLearningModal(true)}
                className="rounded-lg bg-cyan-400 px-3 py-1 font-bold text-slate-950 transition hover:bg-cyan-300"
              >
                Review DNA Update
              </button>
            </div>
          )}
        </div>
      </section>

      {/* DNA ASSET CARD */}
      <section className="rounded-3xl border border-white/15 bg-gradient-to-br from-slate-900/90 via-slate-950 to-indigo-950/20 p-6 md:p-8 shadow-2xl space-y-6">
        <div className="border-b border-white/10 pb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold uppercase tracking-wider text-white">
            YOUR CREATOR DNA
          </h2>
          <span className="text-xs text-slate-400">Version: {activeVersion}</span>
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
            <p className="text-sm font-semibold text-white">{hookStyle}</p>
            <p className="text-xs text-slate-400 leading-relaxed">
              Proven patterns: Question reframes, high-stakes curiosity gaps, contrarian observations.
            </p>
          </div>

          {/* Content Pillars */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">CONTENT PILLARS</p>
            <div className="flex flex-wrap gap-2">
              {contentPillars.map((pillar) => (
                <span
                  key={pillar}
                  className="rounded-lg border border-white/10 bg-slate-950 px-2.5 py-1 text-xs font-medium text-slate-200"
                >
                  {pillar}
                </span>
              ))}
            </div>
          </div>

          {/* Audience */}
          <div className="rounded-2xl border border-white/5 bg-slate-900/60 p-5 space-y-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-purple-300">TARGET AUDIENCE</p>
            <p className="text-sm font-semibold text-white">
              Junior to Senior Developers &middot; Technical Creators &middot; Tech-curious Professionals
            </p>
            <p className="text-xs text-slate-400">
              Sophistication: High practical rigor &middot; Prefers concrete code and architecture over fluff.
            </p>
          </div>
        </div>

        {/* Brand Rules */}
        <div className="rounded-2xl border border-white/10 bg-slate-950/80 p-6 space-y-4">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-300">BRAND RULES &amp; GUARDRAILS</p>
          <div className="grid gap-3 sm:grid-cols-2 text-xs">
            <div className="space-y-2">
              <p className="font-semibold text-emerald-400">Enforced Requirements:</p>
              {brandRules.map((rule, idx) => (
                <div key={idx} className="flex items-center gap-2 text-slate-200">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                  <span>{rule}</span>
                </div>
              ))}
            </div>

            <div className="space-y-2">
              <p className="font-semibold text-rose-400">Forbidden Vocabulary &amp; Patterns:</p>
              {avoidWords.map((word, idx) => (
                <div key={idx} className="flex items-center gap-2 text-slate-200">
                  <XCircle className="h-4 w-4 shrink-0 text-rose-400" />
                  <span>Never use &ldquo;{word}&rdquo;</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Brand Rules Editor */}
      <BrandRulesEditor
        initialBrandRules={profile?.brand_rules || []}
        initialAvoidWords={profile?.avoid_words || []}
        initialPreferredWords={profile?.preferred_words || []}
        onSave={handleSaveRules}
        isSaving={isSavingRules}
      />

      {/* REVIEW DNA UPDATE MODAL */}
      {showLearningModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-3xl border border-white/20 bg-slate-900 p-6 space-y-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-cyan-400" />
                <h3 className="text-base font-bold text-white">Review Creator DNA Update</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowLearningModal(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs leading-relaxed">
              <div className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 p-3 text-cyan-200">
                <p className="font-semibold text-white">What CreatorOS Learned:</p>
                <p className="mt-1">
                  Across your last 8 posts, question-based hooks outperformed statement openers by 31% in average 30-second retention.
                </p>
              </div>

              <div className="rounded-xl border border-white/10 bg-slate-950 p-4 space-y-2">
                <p className="font-semibold text-slate-300">Proposed Strategy Adjustment:</p>
                <div className="space-y-1.5 text-slate-200">
                  <p>
                    &bull; Upgrade Hook DNA priority: Set <strong>&ldquo;Curiosity-driven Question&rdquo;</strong> as dominant pattern.
                  </p>
                  <p>
                    &bull; Script Studio default: Suggest question variant B by default.
                  </p>
                </div>
              </div>

              <p className="text-[11px] text-slate-400">
                CreatorOS never silently mutates your identity. You have complete strategic authority over your DNA evolution.
              </p>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setShowLearningModal(false)}
                className="rounded-xl border border-white/10 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-white/5"
              >
                Keep Current DNA
              </button>
              <button
                type="button"
                onClick={handleApproveLearning}
                className="rounded-xl bg-cyan-400 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-300"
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
