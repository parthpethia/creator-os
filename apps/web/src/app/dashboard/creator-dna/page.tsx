"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { DnaConfidenceMeter } from "../../../components/dna/dna-confidence-meter";
import { DnaListBlock } from "../../../components/dna/dna-list-block";
import { DnaSectionCard } from "../../../components/dna/dna-section-card";

const STORAGE_KEY = "creatoros-upload-onboarding";
const DNA_READY_KEY = "creatoros-dna-ready";

type PersistedUploadState = {
  items?: Array<{ id: string }>;
};

const voiceProfile = [
  { label: "Tone", value: "Educational, Bold, Analytical, Conversational" },
  { label: "Hook Style", value: "Contrarian openings with concrete outcome promises" },
  { label: "Pacing", value: "Fast first 20 seconds, then structured depth" },
  { label: "CTA Behavior", value: "Authority-led close with practical next step" },
];

const contentPillars = [
  "Productivity systems and execution frameworks",
  "Creator business leverage and monetization strategy",
  "Behavior design for consistency and habits",
  "High-performance thinking and decision making",
  "Audience growth through positioning and storytelling",
];

const strategicStrengths = [
  "Strong hooks that create immediate relevance",
  "Clear educational framing with actionable takeaways",
  "High-authority tone that builds trust quickly",
];

const opportunityGaps = [
  "More emotional storytelling to deepen audience connection",
  "Better pattern interrupts in the mid-section for retention",
  "Stronger pacing variation in longer explanations",
];

const creatorRules = [
  "Your scripts perform best when the hook names a painful problem in under two lines.",
  "Your audience responds when you teach with a clear framework, then end with one decisive action.",
  "Authority rises when examples are specific and grounded in real creator outcomes.",
];

const strategicSummary = [
  {
    label: "Creator Archetype",
    value: "The Strategic Educator",
    detail: "You win by turning complex ideas into decisive, practical action.",
  },
  {
    label: "Audience Trust Driver",
    value: "Clarity under authority",
    detail: "Your audience trusts your frameworks because they are concise and usable.",
  },
  {
    label: "Next Growth Lever",
    value: "Emotional contrast",
    detail: "Layering story tension will increase retention and memorability.",
  },
];

function getConfidenceScore(scriptCount: number) {
  if (scriptCount >= 12) return 92;
  if (scriptCount >= 8) return 86;
  if (scriptCount >= 5) return 79;
  if (scriptCount >= 3) return 71;
  return 62;
}

export default function CreatorDnaPage() {
  const router = useRouter();
  const [scriptCount, setScriptCount] = useState<number | null>(null);

  useEffect(() => {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      setScriptCount(0);
      return;
    }
    try {
      const parsed = JSON.parse(raw) as PersistedUploadState;
      setScriptCount(parsed.items?.length ?? 0);
    } catch {
      setScriptCount(0);
    }
  }, []);

  useEffect(() => {
    if (scriptCount === 0) {
      const timer = window.setTimeout(() => {
        router.replace("/dashboard/upload-scripts");
      }, 1100);
      return () => window.clearTimeout(timer);
    }
    if (scriptCount && scriptCount > 0) {
      window.localStorage.setItem(DNA_READY_KEY, "true");
    }
    return undefined;
  }, [router, scriptCount]);

  const confidenceScore = useMemo(() => getConfidenceScore(scriptCount ?? 0), [scriptCount]);

  if (scriptCount === null) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Loading Creator DNA analysis...</p>
      </section>
    );
  }

  if (scriptCount === 0) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Preparing your Creator DNA reveal...</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">
          We need script samples before analysis. Redirecting you to Upload Scripts.
        </p>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Creator Intelligence Reveal</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Your Creator DNA</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          A strategic breakdown of how you think, write, and influence.
        </p>
        <p className="mt-4 text-sm text-cyan-200">Based on {scriptCount} uploaded scripts</p>
        <div className="mt-5 rounded-xl border border-cyan-300/25 bg-cyan-400/10 px-4 py-3">
          <p className="text-xs uppercase tracking-[0.14em] text-cyan-100">Identity Reveal</p>
          <p className="mt-1 text-sm font-semibold text-white">
            CreatorOS recognizes your strategic identity as The Strategic Educator.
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

          <DnaSectionCard
            title="Strategic Executive Summary"
            subtitle="The highest-signal interpretation of your current content system"
          >
            <div className="grid gap-3 md:grid-cols-3">
              {strategicSummary.map((item) => (
                <article key={item.label} className="rounded-xl border border-white/10 bg-slate-900/55 p-4">
                  <p className="text-xs uppercase tracking-[0.12em] text-slate-400">{item.label}</p>
                  <p className="mt-2 text-sm font-semibold text-white">{item.value}</p>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">{item.detail}</p>
                </article>
              ))}
            </div>
          </DnaSectionCard>

          <DnaSectionCard title="Content Pillars" subtitle="Recurring themes CreatorOS sees in your strongest scripts">
            <DnaListBlock items={contentPillars} />
          </DnaSectionCard>

          <DnaSectionCard title="Strategic Strengths" subtitle="What currently gives your content an edge">
            <DnaListBlock items={strategicStrengths} />
          </DnaSectionCard>

          <DnaSectionCard title="Opportunity Gaps" subtitle="Where strategic upgrades can unlock better outcomes">
            <DnaListBlock items={opportunityGaps} tone="opportunity" />
          </DnaSectionCard>

          <DnaSectionCard title="Creator Rules" subtitle="Your scripts perform best when...">
            <DnaListBlock items={creatorRules} />
          </DnaSectionCard>
        </div>

        <aside className="space-y-6">
          <DnaConfidenceMeter score={confidenceScore} />
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Strategic Readout</p>
            <div className="mt-4 space-y-3">
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Primary Influence Mode</p>
                <p className="mt-1 text-sm text-slate-100">Authority + educational clarity</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Highest-Leverage Upgrade</p>
                <p className="mt-1 text-sm text-slate-100">Add emotional contrast in story transitions</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Decision Guidance</p>
                <p className="mt-1 text-sm text-slate-100">
                  Move to Idea Lab now to convert this profile into high-leverage content opportunities.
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
