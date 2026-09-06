"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, getLatestDNA, getLatestIdeas, getLatestScript, getVoiceProfile, getLatestAudience, type BrandVoiceOut, type IdeaOut, type AudiencePersonaOut } from "../../lib/api";
import { useUserContext } from "../../lib/auth/user-context";
import { getContinuityJson, getContinuityString, setContinuityJson, setContinuityString } from "../../lib/continuity/storage";
import { useCreatorProfile } from "../../lib/users/use-creator-profile";
import { BrandVoiceCard } from "../../components/dashboard/brand-voice-card";
import { AudiencePersonaCard } from "../../components/dashboard/audience-persona-card";
import { PerformanceIntelligenceCard } from "../../components/dashboard/PerformanceIntelligenceCard";
import { ComparativeIntelligenceCard } from "../../components/dashboard/ComparativeIntelligenceCard";
import { PerformanceEntryModal } from "../../components/dashboard/PerformanceEntryModal";
import type { GeneratedScriptOut } from "../../lib/api";
import { OpportunityExpansionPanel } from "../../components/dashboard/opportunity-expansion-panel";
import { PersonalizedTrendsCard } from "../../components/dashboard/personalized-trends-card";
import { ExternalLearningDashboard } from "../../components/dashboard/external-learning-dashboard";

import { useWorkspaceState } from "../../lib/hooks/useWorkspaceState";
import type { WorkspaceStateOut } from "../../lib/api/types";

const quickActions = [
  {
    title: "Upload Scripts",
    href: "/dashboard/upload-scripts",
    description: "Ingest your highest-performing content to improve model understanding.",
  },
  {
    title: "Analyze Creator DNA",
    href: "/dashboard/creator-dna",
    description: "Map your voice patterns and messaging edge.",
  },
  {
    title: "Generate New Ideas",
    href: "/dashboard/idea-lab",
    description: "Surface audience-aligned opportunities with strategic upside.",
  },
  {
    title: "Create Script",
    href: "/dashboard/script-studio",
    description: "Turn selected opportunities into ready-to-record scripts.",
  },
];

function getProgressSteps(userId: string | null, workspaceState: WorkspaceStateOut | null) {
  if (!userId) {
    return [
      { label: "Step 1: Upload Scripts", done: false },
      { label: "Step 2: Learn Your Voice", done: false },
      { label: "Step 3: Discover Opportunities", done: false },
      { label: "Step 4: Generate Better Content", done: false },
    ];
  }
  const hasUploads = workspaceState
    ? workspaceState.corpus_ready || workspaceState.onboarding_status !== "not_started"
    : Boolean(getContinuityJson(userId, "upload-onboarding"));
  const dnaReady = workspaceState
    ? workspaceState.dna_status === "ready" || workspaceState.dna_version > 0
    : getContinuityString(userId, "dna-ready") === "true";
  const hasIdea = workspaceState
    ? workspaceState.first_ideas_generated
    : Boolean(getContinuityJson(userId, "selected-idea"));
  const hasScript = workspaceState
    ? workspaceState.first_script_created
    : Boolean(getContinuityJson(userId, "generated-script"));

  return [
    { label: "Step 1: Upload Scripts", done: hasUploads },
    { label: "Step 2: Learn Your Voice", done: dnaReady },
    { label: "Step 3: Discover Opportunities", done: hasIdea },
    { label: "Step 4: Generate Better Content", done: hasScript },
  ];
}


export default function DashboardHomePage() {
  const { user, session } = useUserContext();
  const { workspaceState, updateState: updateWorkspace } = useWorkspaceState();
  const { profile, isLoading: isProfileLoading } = useCreatorProfile();
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [dnaConfidence, setDnaConfidence] = useState<number | null>(null);
  const [bestNextMove, setBestNextMove] = useState<IdeaOut | null>(null);
  const [latestScriptObj, setLatestScriptObj] = useState<GeneratedScriptOut | null>(null);
  const [voiceProfile, setVoiceProfile] = useState<BrandVoiceOut | null>(null);
  const [audiencePersona, setAudiencePersona] = useState<AudiencePersonaOut | null>(null);
  const [isPerfModalOpen, setIsPerfModalOpen] = useState(false);

  useEffect(() => {
    const userId = user?.id;
    const authToken = session?.access_token;
    if (!userId || !authToken) {
      setIsLoading(false);
      return;
    }

    const run = async () => {
      setIsLoading(true);
      setLoadError(null);
      try {
        const [dna, ideas, script, voiceData, audienceData] = await Promise.all([
          getLatestDNA({ userId, authToken }),
          getLatestIdeas({ userId, authToken }),
          getLatestScript({ userId, authToken }),
          getVoiceProfile({ userId, authToken }).catch(() => ({ voice: null })),
          getLatestAudience({ userId, authToken }).catch(() => ({ persona: null })),
        ]);
        setDnaConfidence(dna.profile?.confidence_score ?? null);
        if (dna.profile) {
          setContinuityJson(userId, "dna-profile", dna.profile);
          setContinuityString(userId, "dna-ready", "true");
          if (workspaceState?.dna_status !== "ready") {
            void updateWorkspace({ dna_status: "ready" });
          }
        }
        if (ideas.ideas && ideas.ideas.length > 0 && !workspaceState?.first_ideas_generated) {
          void updateWorkspace({ first_ideas_generated: true });
        }
        if (script.script && !workspaceState?.first_script_created) {
          void updateWorkspace({ first_script_created: true });
        }

        setBestNextMove(ideas.best_next_move ?? null);
        setLatestScriptObj(script.script ?? null);
        setVoiceProfile(voiceData.voice ?? null);
        setAudiencePersona(audienceData.persona ?? null);
      } catch (error) {
        setLoadError(error instanceof ApiError ? error.message : "Unable to load your continuity state.");
      } finally {
        setIsLoading(false);
      }
    };

    void run();
  }, [session?.access_token, user?.id]);

  const intelligenceSignals = [
    {
      label: "Latest Creator DNA",
      value: dnaConfidence !== null ? `${dnaConfidence}% confidence` : "Not analyzed yet",
      context:
        dnaConfidence !== null
          ? "Your strategic profile is ready to guide content decisions."
          : "Upload scripts and run DNA analysis to unlock continuity.",
    },
    {
      label: "Best Next Move",
      value: bestNextMove ? bestNextMove.topic_title : "No idea set yet",
      context: bestNextMove
        ? "CreatorOS recovered your highest-leverage opportunity."
        : "Generate ideas in Idea Lab to get an immediate next move.",
    },
    {
      label: "Resume Latest Script",
      value: latestScriptObj?.title ?? "No script yet",
      context: latestScriptObj
        ? "Jump back into Script Studio and keep shipping."
        : "Your first script will appear here after generation.",
    },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Dashboard Home</p>
        <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">
          {isProfileLoading
            ? "Welcome back"
            : profile?.displayName
              ? `Welcome back, ${profile.displayName}`
              : "Welcome back"}
        </h1>
        {profile?.platformLabel || profile?.nicheLabel ? (
          <p className="mt-2 text-sm text-slate-400">
            {profile.platformLabel ? `Primary platform: ${profile.platformLabel}` : null}
            {profile.platformLabel && profile.nicheLabel ? " · " : null}
            {profile.nicheLabel ? `Primary niche: ${profile.nicheLabel}` : null}
          </p>
        ) : null}
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          This is your creator intelligence command center. Build momentum by training your voice,
          identifying better opportunities, and shipping scripts with strategic clarity.
        </p>
        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {intelligenceSignals.map((signal) => (
            <article key={signal.label} className="rounded-xl border border-white/10 bg-slate-900/70 p-4">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">{signal.label}</p>
              <p className="mt-2 text-sm font-semibold text-white">{signal.value}</p>
              <p className="mt-1 text-xs text-slate-400">{signal.context}</p>
            </article>
          ))}
        </div>
        {isLoading ? <p className="mt-4 text-xs text-slate-400">Syncing continuity state...</p> : null}
        {loadError ? <p className="mt-4 text-xs text-rose-200">Continuity sync issue: {loadError}</p> : null}
      </section>

      <BrandVoiceCard voice={voiceProfile} />

      <AudiencePersonaCard persona={audiencePersona} />

      <PerformanceIntelligenceCard />

      <ComparativeIntelligenceCard />

      <ExternalLearningDashboard creatorId={user?.id ?? null} />

      <PersonalizedTrendsCard />

      {latestScriptObj && latestScriptObj.is_published && (
        <div className="flex justify-end">
          <button
            onClick={() => setIsPerfModalOpen(true)}
            className="rounded-lg bg-white/5 border border-white/10 px-4 py-2 text-sm font-medium text-white hover:bg-white/10 transition-colors"
          >
            Log Performance for Latest Script
          </button>
        </div>
      )}

      {latestScriptObj && (
        <PerformanceEntryModal
          scriptId={latestScriptObj.id}
          isOpen={isPerfModalOpen}
          onClose={() => setIsPerfModalOpen(false)}
          onSuccess={() => {
            setIsPerfModalOpen(false);
          }}
        />
      )}

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <h2 className="text-lg font-semibold text-white md:text-xl">Strategic Actions</h2>
          <p className="text-sm text-slate-400">Recommended order: DNA first, then ideas, then scripts.</p>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {quickActions.map((action) => (
            <Link
              key={action.title}
              href={action.href}
              className="rounded-xl border border-white/10 bg-slate-900/70 p-5 transition hover:border-white/20"
            >
              <p className="text-base font-semibold text-white">{action.title}</p>
              <p className="mt-2 text-sm text-slate-300">{action.description}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <h2 className="text-lg font-semibold text-white md:text-xl">Progress</h2>
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {getProgressSteps(user?.id ?? null, workspaceState).map((step) => {
            const firstIncomplete = getProgressSteps(user?.id ?? null, workspaceState).find((s) => !s.done);
            const isCurrent = !step.done && step.label === firstIncomplete?.label;
            return (
              <div key={step.label} className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <div className="flex items-center justify-between gap-3">
                  <p className="text-sm font-medium text-slate-200">{step.label}</p>
                  <span
                    className={`rounded-full px-2 py-1 text-xs ${
                      step.done
                        ? "border border-emerald-300/30 bg-emerald-400/10 text-emerald-200"
                        : isCurrent
                          ? "border border-cyan-300/30 bg-cyan-400/10 text-cyan-200"
                          : "border border-white/15 bg-white/5 text-slate-400"
                    }`}
                  >
                    {step.done ? "Done" : isCurrent ? "Next" : "Upcoming"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
