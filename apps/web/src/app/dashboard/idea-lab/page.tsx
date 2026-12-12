"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { IdeaCard } from "../../../components/ideas/idea-card";
import { IdeaFilters } from "../../../components/ideas/idea-filters";
import { CustomIdeaModal } from "../../../components/ideas/custom-idea-modal";
import type { IdeaCategory, IdeaFormat, IdeaGoal, IdeaItem } from "../../../components/ideas/idea-types";
import {
  ApiError,
  generateIdeas,
  getLatestDNA,
  getLatestIdeas,
  getWorkspaceState,
  saveIdea,
  createCustomIdea,
  regenerateSimilarIdea,
  type CreatorProfileOut,
  type IdeasGenerateResponse,
} from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";
import {
  getContinuityJson,
  getContinuityString,
  setContinuityJson,
  setContinuityString,
} from "../../../lib/continuity/storage";

const DNA_READY_KEY = "dna-ready";
const UPLOAD_KEY = "upload-onboarding";
const DNA_PROFILE_KEY = "dna-profile";
const IDEAS_CACHE_KEY = "generated-ideas";
const SELECTED_IDEA_KEY = "selected-idea";

type UploadState = {
  contentStyle?: "short-form" | "long-form" | "mixed";
};

type CachedIdeas = {
  ideas: IdeaItem[];
  bestNextMove: IdeaItem | null;
};

function normalizeFormat(value: string): IdeaFormat {
  const normalized = value.toLowerCase();
  if (normalized === "short-form") return "Short-form";
  if (normalized === "long-form") return "Long-form";
  if (normalized === "carousel") return "Carousel";
  return "Thread";
}

function normalizeCategory(value: string): IdeaCategory {
  const normalized = value.toLowerCase();
  if (normalized === "viral") return "Viral";
  if (normalized === "evergreen") return "Evergreen";
  if (normalized === "authority") return "Authority";
  return "Community";
}

function normalizeGoal(value: string): IdeaGoal {
  const normalized = value.toLowerCase();
  if (normalized === "growth") return "Growth";
  if (normalized === "authority") return "Authority";
  return "Engagement";
}

function mapIdeaResponseToItem(response: IdeasGenerateResponse): CachedIdeas {
  const mappedIdeas: IdeaItem[] = response.ideas.map((idea) => ({
    id: idea.id,
    topicTitle: idea.topic_title,
    hookAngle: idea.hook_angle,
    whyFitsDna: idea.why_fits_dna,
    format: normalizeFormat(idea.recommended_format),
    category: normalizeCategory(idea.category),
    goal: normalizeGoal(idea.strategic_goal),
    strategicValue: idea.strategic_value_score,
    isSaved: idea.is_saved,
    scores: idea.scores,
    whyThisCreator: idea.why_this_creator,
    whyNow: idea.why_now,
    supportingEvidence: idea.supporting_evidence,
    evidenceStrength: idea.evidence_strength,
    creatorFitScore: idea.creator_fit_score,
    outcomeStatus: idea.outcome_status,
  }));

  const bestNextMove = response.best_next_move
    ? {
        id: response.best_next_move.id,
        topicTitle: response.best_next_move.topic_title,
        hookAngle: response.best_next_move.hook_angle,
        whyFitsDna: response.best_next_move.why_fits_dna,
        format: normalizeFormat(response.best_next_move.recommended_format),
        category: normalizeCategory(response.best_next_move.category),
        goal: normalizeGoal(response.best_next_move.strategic_goal),
        strategicValue: response.best_next_move.strategic_value_score,
        isSaved: response.best_next_move.is_saved,
        scores: response.best_next_move.scores,
        whyThisCreator: response.best_next_move.why_this_creator,
        whyNow: response.best_next_move.why_now,
        supportingEvidence: response.best_next_move.supporting_evidence,
        evidenceStrength: response.best_next_move.evidence_strength,
        creatorFitScore: response.best_next_move.creator_fit_score,
        outcomeStatus: response.best_next_move.outcome_status,
      }
    : null;

  return { ideas: mappedIdeas, bestNextMove };
}

export default function IdeaLabPage() {
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const [ready, setReady] = useState<boolean | null>(null);
  const [dnaRestoreChecked, setDnaRestoreChecked] = useState(false);
  const [dnaRestoreError, setDnaRestoreError] = useState<string | null>(null);
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [contentStyle, setContentStyle] = useState<string>("mixed");
  const [ideas, setIdeas] = useState<IdeaItem[]>([]);
  const [bestNextMove, setBestNextMove] = useState<IdeaItem | null>(null);
  const [isGenerating, setIsGenerating] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [formatFilter, setFormatFilter] = useState<IdeaFormat | "All">("All");
  const [categoryFilter, setCategoryFilter] = useState<IdeaCategory | "All">("All");
  const [goalFilter, setGoalFilter] = useState<IdeaGoal | "All">("All");
  const [didRestoreIdeas, setDidRestoreIdeas] = useState(false);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);
  const [isCustomModalOpen, setIsCustomModalOpen] = useState(false);
  const [isSubmittingCustom, setIsSubmittingCustom] = useState(false);
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const handleSaveIdea = async (id: string, isSaved: boolean) => {
    if (!userId || !authToken) return;
    await saveIdea(id, isSaved, { userId, authToken });
    setIdeas((prev) =>
      prev.map((i) => (i.id === id ? { ...i, isSaved } : i)),
    );
  };

  const handleRegenerateSimilar = async (id: string) => {
    if (!userId || !authToken) return;
    const res = await regenerateSimilarIdea(id, { userId, authToken });
    const mapped: IdeaItem = {
      id: res.id,
      topicTitle: res.topic_title,
      hookAngle: res.hook_angle,
      whyFitsDna: res.why_fits_dna,
      format: normalizeFormat(res.recommended_format),
      category: normalizeCategory(res.category),
      goal: normalizeGoal(res.strategic_goal),
      strategicValue: res.strategic_value_score,
      isSaved: res.is_saved,
      scores: res.scores,
    };
    setIdeas((prev) => [mapped, ...prev]);
  };

  const handleCreateCustomIdea = async (data: {
    topic: string;
    goal: IdeaGoal;
    format: IdeaFormat;
  }) => {
    if (!userId || !authToken) return;
    setIsSubmittingCustom(true);
    try {
      const res = await createCustomIdea(
        {
          topic: data.topic,
          goal: data.goal,
          format: data.format.toLowerCase(),
        },
        { userId, authToken },
      );
      const mapped: IdeaItem = {
        id: res.id,
        topicTitle: res.topic_title,
        hookAngle: res.hook_angle,
        whyFitsDna: res.why_fits_dna,
        format: normalizeFormat(res.recommended_format),
        category: normalizeCategory(res.category),
        goal: normalizeGoal(res.strategic_goal),
        strategicValue: res.strategic_value_score,
        isSaved: res.is_saved,
        scores: res.scores,
      };
      setIdeas((prev) => [mapped, ...prev]);
    } finally {
      setIsSubmittingCustom(false);
    }
  };

  useEffect(() => {
    const hydrate = async () => {
      if (isLoading) return;
      if (!userId) return;
      if (hydratedUserId === userId) return;

      // Reset state when user changes (prevents any in-memory leakage).
      setIdeas([]);
      setBestNextMove(null);
      setErrorMessage(null);
      setDidRestoreIdeas(false);
      setIsGenerating(true);
      setReady(null);
      setProfile(null);
      setContentStyle("mixed");
      setDnaRestoreChecked(false);
      setDnaRestoreError(null);

      setHydratedUserId(userId);

      // DNA gate: local continuity may be empty on fresh devices.
      // Only set ready=false after a backend check confirms no DNA exists.
      const dnaReadyLocal = getContinuityString(userId, DNA_READY_KEY) === "true";

      const uploadState = getContinuityJson<UploadState>(userId, UPLOAD_KEY);
      if (uploadState?.contentStyle) setContentStyle(uploadState.contentStyle);

      if (authToken) {
        try {
          const [latestDna, wsState] = await Promise.all([
            getLatestDNA({ userId, authToken }),
            getWorkspaceState({ authToken }).catch(() => null),
          ]);
          const serverStyle = wsState?.preferred_content_style || latestDna.profile?.preferred_content_style;
          if (serverStyle === "short-form" || serverStyle === "long-form" || serverStyle === "mixed") {
            setContentStyle(serverStyle);
          }
          if (latestDna.profile) {
            setProfile(latestDna.profile);
            setReady(true);
            setContinuityJson(userId, DNA_PROFILE_KEY, latestDna.profile);
            setContinuityString(userId, DNA_READY_KEY, "true");
            setDnaRestoreChecked(true);
          } else {
            setReady(false);
            setDnaRestoreChecked(true);
          }
        } catch {
          // Restore failed (network/backend). Don't redirect-loop on unknown state.
          setDnaRestoreError("Unable to restore Creator DNA right now.");
          setReady(dnaReadyLocal ? true : null);
          setDnaRestoreChecked(true);
        }
      } else {
        setReady(dnaReadyLocal ? true : null);
        setDnaRestoreChecked(true);
      }

      const cachedIdeas = getContinuityJson<CachedIdeas>(userId, IDEAS_CACHE_KEY);
      if (cachedIdeas && cachedIdeas.ideas?.length) {
        setIdeas(cachedIdeas.ideas ?? []);
        setBestNextMove(cachedIdeas.bestNextMove ?? null);
        setDidRestoreIdeas(true);
        setIsGenerating(false);
        return;
      }

      if (authToken) {
        try {
          const latestIdeas = await getLatestIdeas({ userId, authToken });
          if (latestIdeas.ideas?.length) {
            const mapped = mapIdeaResponseToItem(latestIdeas);
            setIdeas(mapped.ideas);
            setBestNextMove(mapped.bestNextMove);
            setContinuityJson(userId, IDEAS_CACHE_KEY, mapped);
            setDidRestoreIdeas(true);
            setIsGenerating(false);
            return;
          }
        } catch {
          // Generation fallback handles this.
        }
      }
      setDidRestoreIdeas(true);
      setIsGenerating(false);
    };

    void hydrate();
  }, [authToken, hydratedUserId, isLoading, userId]);

  const runGeneration = async () => {
    if (!userId || !authToken || !profile) return;
    setIsGenerating(true);
    setErrorMessage(null);
    try {
      const response = await generateIdeas(
        {
          count: 12,
          platform: null,
          niche: profile.content_pillars[0] ?? null,
          content_style: contentStyle,
        },
        { userId, authToken },
      );
      const mapped = mapIdeaResponseToItem(response);
      setIdeas(mapped.ideas);
      setBestNextMove(mapped.bestNextMove);
      setContinuityJson(userId, IDEAS_CACHE_KEY, mapped);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "Failed to generate ideas. Please retry.");
      setIdeas([]);
      setBestNextMove(null);
    } finally {
      setIsGenerating(false);
    }
  };

  useEffect(() => {
    if (ready && profile && userId && authToken && didRestoreIdeas && ideas.length === 0) {
      void runGeneration();
    }
  }, [ready, profile, userId, authToken, didRestoreIdeas, ideas.length]);


  const filteredIdeas = useMemo(
    () =>
      ideas.filter((idea) => {
        const formatMatch = formatFilter === "All" || idea.format === formatFilter;
        const categoryMatch = categoryFilter === "All" || idea.category === categoryFilter;
        const goalMatch = goalFilter === "All" || idea.goal === goalFilter;
        return formatMatch && categoryMatch && goalMatch;
      }),
    [ideas, formatFilter, categoryFilter, goalFilter],
  );

  const authorityCount = filteredIdeas.filter((idea) => idea.category === "Authority").length;
  const growthCount = filteredIdeas.filter((idea) => idea.goal === "Growth").length;
  const avgStrategicValue = filteredIdeas.length
    ? Math.round(filteredIdeas.reduce((sum, idea) => sum + idea.strategicValue, 0) / filteredIdeas.length)
    : 0;

  if (dnaRestoreError) {
    return (
      <section className="rounded-2xl border border-rose-300/30 bg-rose-400/10 p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Continuity sync issue</h1>
        <p className="mt-3 text-sm text-rose-100 md:text-base">{dnaRestoreError}</p>
        <p className="mt-2 text-xs text-slate-200">
          Your CreatorOS identity is safe. Retry, or jump to Creator DNA to restore again.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => router.refresh()}
            className="inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Retry Sync
          </button>
          <Link
            href="/dashboard/creator-dna"
            className="inline-flex rounded-xl border border-white/20 bg-white/10 px-5 py-3 text-sm font-semibold text-white transition hover:bg-white/15"
          >
            Open Creator DNA
          </Link>
        </div>
      </section>
    );
  }

  if (ready === null || (isGenerating && !ideas.length)) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Generating strategic opportunities...</p>
      </section>
    );
  }

  if (!ready || !profile || !userId || !authToken) {
    return (
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex items-center gap-2 text-cyan-400">
          <span className="flex h-2 w-2 rounded-full bg-cyan-400" />
          <span className="text-xs font-bold uppercase tracking-[0.16em]">Creator DNA Required</span>
        </div>
        <h1 className="mt-2 text-2xl font-extrabold text-white md:text-3xl">Idea Lab Needs Your DNA</h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-300">
          CreatorOS ranks ideas by cross-referencing market momentum with your authentic voice and past content resonance. Set up your Creator DNA first to unlock explainable opportunity scoring.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/dashboard/creator-dna"
            className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 shadow transition hover:bg-cyan-300"
          >
            <span>Open Creator DNA</span>
          </Link>
          <Link
            href="/dashboard/upload-scripts"
            className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-5 py-2.5 text-xs font-semibold text-slate-200 transition hover:bg-white/10"
          >
            <span>Upload Past Scripts</span>
          </Link>
          <Link
            href="/dashboard/demo"
            className="inline-flex items-center gap-2 rounded-xl border border-indigo-400/40 bg-indigo-500/10 px-5 py-2.5 text-xs font-semibold text-indigo-200 transition hover:bg-indigo-500/20"
          >
            <span>Explore Demo (Alex Sharma)</span>
          </Link>
        </div>
      </section>
    );
  }

  if (errorMessage) {
    return (
      <section className="rounded-2xl border border-rose-300/30 bg-rose-400/10 p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Idea generation failed</h1>
        <p className="mt-3 text-sm text-rose-100 md:text-base">{errorMessage}</p>
        <button
          type="button"
          onClick={() => void runGeneration()}
          className="mt-5 inline-flex rounded-xl border border-rose-200/40 bg-rose-400/10 px-5 py-3 text-sm font-semibold text-rose-100 transition hover:bg-rose-400/20"
        >
          Retry Generation
        </button>
      </section>
    );
  }

  if (!ideas.length) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">No opportunities generated yet</h1>
        <p className="mt-3 text-sm text-slate-300 md:text-base">
          CreatorOS is ready to generate ideas from your DNA profile. Try generating again.
        </p>
        <button
          type="button"
          onClick={() => void runGeneration()}
          className="mt-5 inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
        >
          Retry Generation
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Idea Intelligence</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Idea Lab</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          Strategic content opportunities designed for your voice, audience, and growth.
        </p>
        <p className="mt-4 text-sm text-cyan-200">
          Personalized context: your content style preference is <span className="font-semibold capitalize">{contentStyle}</span>.
        </p>
        <div className="mt-5 grid gap-3 md:grid-cols-3">
          <article className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">DNA Priority Pillar</p>
            <p className="mt-2 text-sm font-semibold text-white">{profile.content_pillars[0] ?? "Creator Strategy"}</p>
          </article>
          <article className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Core Strength Signal</p>
            <p className="mt-2 text-sm font-semibold text-white">{profile.strategic_strengths[0] ?? "Strategic clarity"}</p>
          </article>
          <article className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Strategic Gap Focus</p>
            <p className="mt-2 text-sm font-semibold text-white">{profile.opportunity_gaps[0] ?? "Retention pacing"}</p>
          </article>
        </div>
      </section>

      {bestNextMove ? (
        <section className="rounded-2xl border border-cyan-300/25 bg-cyan-400/10 p-5 md:p-6">
          <p className="text-xs uppercase tracking-[0.14em] text-cyan-100">Best Next Move</p>
          <h2 className="mt-2 text-xl font-semibold text-white md:text-2xl">{bestNextMove.topicTitle}</h2>
          <p className="mt-2 text-sm text-slate-100">
            <span className="font-semibold">Hook angle: </span>
            {bestNextMove.hookAngle}
          </p>
          <p className="mt-2 text-sm text-slate-100">
            <span className="font-semibold">Why now: </span>
            Highest strategic value based on your real Creator DNA profile.
          </p>
          <p className="mt-2 text-sm text-slate-100">
            <span className="font-semibold">DNA fit: </span>
            {bestNextMove.whyFitsDna}
          </p>
          <div className="mt-4">
            <Link
              href="/dashboard/script-studio"
              onClick={() => {
                if (userId) {
                  setContinuityJson(userId, SELECTED_IDEA_KEY, bestNextMove);
                }
              }}
              className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
            >
              Generate Script from This Idea
            </Link>
          </div>
        </section>
      ) : null}

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <p className="text-sm font-semibold text-white">Content Strategy Insight</p>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          CreatorOS sees your strongest performance pattern when {profile.strategic_strengths[0]?.toLowerCase() ?? "clear authority"} is paired
          with {profile.cta_style.toLowerCase()} and applied to {profile.content_pillars[0]?.toLowerCase() ?? "high-value creator topics"}.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-white/10 bg-slate-900/60 px-3 py-2.5">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Avg Value</p>
            <p className="mt-1 text-sm font-semibold text-emerald-100">{avgStrategicValue}</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 px-3 py-2.5">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Growth Plays</p>
            <p className="mt-1 text-sm font-semibold text-cyan-100">{growthCount}</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 px-3 py-2.5">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Authority Plays</p>
            <p className="mt-1 text-sm font-semibold text-indigo-100">{authorityCount}</p>
          </div>
        </div>
      </section>

      <IdeaFilters
        format={formatFilter}
        category={categoryFilter}
        goal={goalFilter}
        onFormatChange={setFormatFilter}
        onCategoryChange={setCategoryFilter}
        onGoalChange={setGoalFilter}
      />

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-white">Personalized Idea Feed</h2>
            <p className="text-sm text-slate-400">{filteredIdeas.length} strategic opportunities</p>
          </div>
          <button
            type="button"
            onClick={() => setIsCustomModalOpen(true)}
            className="inline-flex items-center justify-center rounded-xl bg-cyan-400 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300"
          >
            + Add My Own Topic
          </button>
        </div>
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          {filteredIdeas.map((idea) => (
            <IdeaCard
              key={idea.id}
              idea={idea}
              onSaveIdea={handleSaveIdea}
              onRegenerateSimilar={handleRegenerateSimilar}
            />
          ))}
        </div>
      </section>

      <CustomIdeaModal
        isOpen={isCustomModalOpen}
        onClose={() => setIsCustomModalOpen(false)}
        onSubmit={handleCreateCustomIdea}
        isSubmitting={isSubmittingCustom}
      />
    </div>
  );
}
