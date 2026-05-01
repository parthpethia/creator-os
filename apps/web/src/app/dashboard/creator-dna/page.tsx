"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { DnaConfidenceMeter } from "../../../components/dna/dna-confidence-meter";
import { DnaListBlock } from "../../../components/dna/dna-list-block";
import { DnaSectionCard } from "../../../components/dna/dna-section-card";
import { ApiError, getLatestDNA, type CreatorProfileOut } from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";

const STORAGE_KEY = "creatoros-upload-onboarding";
const DNA_READY_KEY = "creatoros-dna-ready";
const DNA_PROFILE_KEY = "creatoros-dna-profile";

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
  const { user, session } = useUserContext();
  const [scriptCount, setScriptCount] = useState<number | null>(null);
  const [profile, setProfile] = useState<CreatorProfileOut | null>(null);
  const [profileState, setProfileState] = useState<"loading" | "ready" | "missing" | "invalid">("loading");
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      setScriptCount(0);
      return;
    }
    try {
      const parsed = JSON.parse(raw) as PersistedUploadState;
      setScriptCount(parsed.confirmed_script_count ?? parsed.items?.length ?? 0);
    } catch {
      setScriptCount(0);
    }

    const loadProfile = async () => {
      const rawProfile = window.localStorage.getItem(DNA_PROFILE_KEY);
      if (rawProfile) {
        try {
          const parsed = JSON.parse(rawProfile) as unknown;
          if (isValidProfile(parsed)) {
            setProfile(parsed);
            setProfileState("ready");
            return;
          }
        } catch {
          // Continue to backend fallback.
        }
      }

      if (!user?.id || !session?.access_token) {
        setProfileState("missing");
        return;
      }

      try {
        const response = await getLatestDNA({ userId: user.id, authToken: session.access_token });
        if (!response.profile) {
          setProfileState("missing");
          return;
        }
        setProfile(response.profile);
        window.localStorage.setItem(DNA_PROFILE_KEY, JSON.stringify(response.profile));
        window.localStorage.setItem(DNA_READY_KEY, "true");
        setProfileState("ready");
      } catch (error) {
        setLoadError(error instanceof ApiError ? error.message : "Unable to restore Creator DNA.");
        setProfileState("missing");
      }
    };

    void loadProfile();
  }, [session?.access_token, user?.id]);

  useEffect(() => {
    if (scriptCount === 0 && profileState !== "ready") {
      const timer = window.setTimeout(() => {
        router.replace("/dashboard/upload-scripts");
      }, 1100);
      return () => window.clearTimeout(timer);
    }
    if (scriptCount && scriptCount > 0 && profileState === "ready") {
      window.localStorage.setItem(DNA_READY_KEY, "true");
    }
    return undefined;
  }, [router, scriptCount, profileState]);

  if (scriptCount === null || profileState === "loading") {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Loading Creator DNA analysis from your real script profile...</p>
      </section>
    );
  }

  if (scriptCount === 0 && profileState !== "ready") {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Preparing your Creator DNA reveal...</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">
          We need script samples before analysis. Redirecting you to Upload Scripts.
        </p>
      </section>
    );
  }

  if (profileState === "missing") {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Creator DNA profile not found</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">
          We found your uploaded scripts, but your DNA profile is not yet available. Run analysis from Upload Scripts to continue.
        </p>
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
          Based on your real uploaded scripts ({Math.max(scriptCount ?? 1, 1)})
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
