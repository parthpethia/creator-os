"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { DnaConfidenceMeter } from "../../../components/dna/dna-confidence-meter";
import { DnaListBlock } from "../../../components/dna/dna-list-block";
import { DnaSectionCard } from "../../../components/dna/dna-section-card";
import { BrandRulesEditor } from "../../../components/dna/brand-rules-editor";
import { ApiError, getLatestDNA, updateCreatorDNA, type CreatorProfileOut } from "../../../lib/api";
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

function isValidProfile(value: unknown): value is CreatorProfileOut {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<CreatorProfileOut>;
  return (
    typeof candidate.tone === "string" &&
    typeof candidate.hook_style === "string" &&
    Array.isArray(candidate.hook_style_patterns) &&
    typeof candidate.pacing === "string" &&
    typeof candidate.cta_style === "string" &&
    Array.isArray(candidate.content_pillars) &&
    Array.isArray(candidate.strategic_strengths) &&
    Array.isArray(candidate.opportunity_gaps) &&
    Array.isArray(candidate.creator_rules_summary) &&
    typeof candidate.confidence_score === "number"
  );
}

export default function CreatorDnaPage() {
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const [scriptCount, setScriptCount] = useState<number | null>(null);
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [profileState, setProfileState] = useState<"loading" | "ready" | "missing" | "invalid">("loading");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);
  const [shouldRedirectToUpload, setShouldRedirectToUpload] = useState(false);
  const [isSavingRules, setIsSavingRules] = useState(false);
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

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

  useEffect(() => {
    if (isLoading) return;
    if (!userId) return;
    if (hydratedUserId === userId) return;
    setHydratedUserId(userId);

    // Reset per-user state to prevent any cross-account flash.
    setProfile(null);
    setProfileState("loading");
    setLoadError(null);
    setShouldRedirectToUpload(false);

    const persistedUpload = getContinuityJson<PersistedUploadState>(userId, STORAGE_KEY);
    if (persistedUpload) {
      setScriptCount(persistedUpload.confirmed_script_count ?? persistedUpload.items?.length ?? 0);
    } else {
      // Fresh browser/device: local continuity is empty; don't assume 0.
      setScriptCount(null);
    }

    const loadProfile = async () => {
      setLoadError(null);
      setShouldRedirectToUpload(false);

      const cachedProfile = getContinuityJson<unknown>(userId, DNA_PROFILE_KEY);
      if (cachedProfile && isValidProfile(cachedProfile)) {
        setProfile(cachedProfile);
        setContinuityString(userId, DNA_READY_KEY, "true");
        setProfileState("ready");
        return;
      }

      if (cachedProfile && !isValidProfile(cachedProfile)) {
        // Prevent stale/invalid local data from blocking a clean backend restore.
        removeContinuityKey(userId, DNA_PROFILE_KEY);
        removeContinuityKey(userId, DNA_READY_KEY);
      }

      if (!authToken) return;

      try {
        const response = await getLatestDNA({ userId, authToken });
        if (!response.profile) {
          setProfileState("missing");
          // Only auto-redirect after backend confirms no DNA exists.
          setShouldRedirectToUpload(true);
          return;
        }
        setProfile(response.profile);
        setContinuityJson(userId, DNA_PROFILE_KEY, response.profile);
        setContinuityString(userId, DNA_READY_KEY, "true");
        setProfileState("ready");
      } catch (error) {
        setLoadError(error instanceof ApiError ? error.message : "Unable to restore Creator DNA.");
        // Network/backend error: keep user here (no auto-redirect loops).
        setProfileState("missing");
      }
    };

    void loadProfile();
  }, [authToken, hydratedUserId, isLoading, userId]);


  if (isLoading) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Restoring your CreatorOS session...</p>
      </section>
    );
  }

  if (profileState === "loading") {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Loading Creator DNA analysis from your real script profile...</p>
      </section>
    );
  }

  if (profileState === "missing") {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Creator DNA profile not found</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">
          {(scriptCount ?? 0) > 0
            ? "We restored your script uploads, but your Creator DNA profile is not available yet. Run analysis from Upload Scripts to continue."
            : "CreatorOS couldn't restore a Creator DNA profile for this account yet. Upload scripts and run DNA analysis to build your identity."}
        </p>
        {shouldRedirectToUpload ? (
          <p className="mt-2 text-xs text-slate-400">Redirecting you to Upload Scripts...</p>
        ) : null}
        {loadError ? <p className="mt-2 text-xs text-rose-200">Restore issue: {loadError}</p> : null}
        <Link
          href="/dashboard/upload-scripts"
          className="mt-5 inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
        >
          Return to Upload Scripts
        </Link>
      </section>
    );
  }

  if (profileState === "invalid" || !profile) {
    return (
      <section className="rounded-2xl border border-amber-300/30 bg-amber-400/10 p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Creator DNA data needs refresh</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-200 md:text-base">
          The stored DNA profile is invalid or outdated. Re-run analysis so CreatorOS can rebuild your strategic identity reliably.
        </p>
        <Link
          href="/dashboard/upload-scripts"
          className="mt-5 inline-flex rounded-xl border border-white/20 bg-white/10 px-5 py-3 text-sm font-semibold text-white transition hover:bg-white/15"
        >
          Re-run DNA Analysis
        </Link>
      </section>
    );
  }

  const voiceProfile = [
    { label: "Tone", value: profile.tone },
    { label: "Hook Style", value: profile.hook_style },
    { label: "Hook Style Patterns", value: profile.hook_style_patterns.join(", ") },
    { label: "Pacing", value: profile.pacing },
    { label: "CTA Behavior", value: profile.cta_style },
  ];
  const primaryStrength = profile.strategic_strengths[0] ?? "clear educational authority";
  const primaryGap = profile.opportunity_gaps[0] ?? "emotional resonance";
  const primaryPillar = profile.content_pillars[0] ?? "creator strategy";
  const identityArchetype = profile.tone.toLowerCase().includes("analytical")
    ? "Strategic Architect"
    : "Strategic Educator";

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Creator Intelligence Reveal</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Your Creator DNA</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          A strategic breakdown of how you think, write, and influence.
        </p>
        <p className="mt-4 text-sm text-cyan-200">
          {scriptCount !== null && scriptCount > 0
            ? `Based on your real uploaded scripts (${scriptCount})`
            : "Based on your real uploaded scripts"}
        </p>
        <div className="mt-5 rounded-xl border border-cyan-300/25 bg-cyan-400/10 px-4 py-3">
          <p className="text-xs uppercase tracking-[0.14em] text-cyan-100">Identity Reveal</p>
          <p className="mt-1 text-sm font-semibold text-white">
            CreatorOS reverse-engineered your strategic identity from your own content patterns.
          </p>
        </div>
        <div className="mt-3 rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Strategic Identity</p>
          <p className="mt-1 text-sm font-semibold text-white">{identityArchetype}</p>
          <p className="mt-2 text-sm text-slate-300">
            Your authority compounds when you lead with <span className="text-slate-100">{primaryStrength.toLowerCase()}</span>,
            teach through <span className="text-slate-100">{primaryPillar.toLowerCase()}</span>, and improve{" "}
            <span className="text-slate-100">{primaryGap.toLowerCase()}</span>.
          </p>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="space-y-6">
          <DnaSectionCard title="Voice Profile" subtitle="How CreatorOS models your communication style">
            <div className="grid gap-3 md:grid-cols-2">
              {voiceProfile.map((item) => (
                <article key={item.label} className="rounded-xl border border-white/10 bg-slate-900/55 p-4">
                  <p className="text-xs uppercase tracking-[0.12em] text-slate-400">{item.label}</p>
                  <p className="mt-2 text-sm font-medium text-slate-100">{item.value}</p>
                </article>
              ))}
            </div>
          </DnaSectionCard>

          <DnaSectionCard title="Content Pillars" subtitle="Recurring themes CreatorOS sees in your strongest scripts">
            <DnaListBlock items={profile.content_pillars} />
          </DnaSectionCard>

          <DnaSectionCard title="Strategic Strengths" subtitle="What currently gives your content an edge">
            <DnaListBlock items={profile.strategic_strengths} />
          </DnaSectionCard>

          <DnaSectionCard title="Opportunity Gaps" subtitle="Where strategic upgrades can unlock better outcomes">
            <DnaListBlock items={profile.opportunity_gaps} tone="opportunity" />
          </DnaSectionCard>

          <DnaSectionCard title="Creator Rules Summary" subtitle="Your scripts perform best when...">
            <DnaListBlock items={profile.creator_rules_summary} />
          </DnaSectionCard>

          <BrandRulesEditor
            initialBrandRules={profile.brand_rules ?? []}
            initialAvoidWords={profile.avoid_words ?? []}
            initialPreferredWords={profile.preferred_words ?? []}
            onSave={handleSaveRules}
            isSaving={isSavingRules}
          />
        </div>

        <aside className="space-y-6">
          <DnaConfidenceMeter score={profile.confidence_score} />
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Strategic Readout</p>
            <div className="mt-4 space-y-3">
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Primary Influence Mode</p>
                <p className="mt-1 text-sm text-slate-100">{profile.tone}</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Highest-Leverage Upgrade</p>
                <p className="mt-1 text-sm text-slate-100">{profile.opportunity_gaps[0] ?? "Refine emotional resonance patterns"}</p>
              </div>
              <div className="rounded-xl border border-emerald-300/25 bg-emerald-400/10 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-emerald-100">Trust Signal</p>
                <p className="mt-1 text-sm text-slate-100">
                  This profile is generated from your real uploaded scripts, not a generic template.
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Decision Guidance</p>
                <p className="mt-1 text-sm text-slate-100">
                  Move to Idea Lab now to convert your real DNA profile into high-leverage opportunities.
                </p>
              </div>
            </div>
            <Link
              href="/dashboard/idea-lab"
              className="mt-5 inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
            >
              Continue to Idea Lab
            </Link>
          </section>
        </aside>
      </div>
    </div>
  );
}
