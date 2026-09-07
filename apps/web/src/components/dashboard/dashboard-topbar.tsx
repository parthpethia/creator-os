"use client";

import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import { useMemo } from "react";

import { useUserContext } from "../../lib/auth/user-context";
import { getContinuityJson } from "../../lib/continuity/storage";
import { useCreatorProfile } from "../../lib/users/use-creator-profile";

function getVoiceConfidenceLabel(confidenceScore: number | null): string {
  if (confidenceScore === null) return "Voice Confidence: Not analyzed";
  if (confidenceScore >= 80) return "Voice Confidence: High";
  if (confidenceScore >= 55) return "Voice Confidence: Medium";
  return "Voice Confidence: Early";
}

export function DashboardTopbar() {
  const router = useRouter();
  const pathname = usePathname();
  const { user, signOut } = useUserContext();
  const { profile, isLoading: isProfileLoading } = useCreatorProfile();

  const isDemo = pathname === "/dashboard/demo";
  const isProfileIncomplete = Boolean(user) && !isProfileLoading && (!profile?.platformLabel || !profile?.nicheLabel);

  const dnaConfidenceScore = useMemo(() => {
    if (isDemo) return 87;
    const userId = user?.id;
    if (!userId) return null;
    const cached = getContinuityJson<{ confidence_score?: unknown }>(userId, "dna-profile");
    const value = cached?.confidence_score;
    return typeof value === "number" ? value : null;
  }, [isDemo, user?.id]);

  const handleLogout = async () => {
    try {
      if (user) {
        await signOut();
      }
    } catch {
      // safe fallback
    }
    router.push("/auth/login");
  };

  const displayName = isDemo
    ? "Alex Sharma (Demo Persona)"
    : isProfileLoading
    ? "Loading..."
    : (profile?.displayName ?? profile?.email ?? "Creator");

  const platformLabel = isDemo ? "YouTube" : profile?.platformLabel;
  const nicheLabel = isDemo ? "AI & Developer Productivity" : profile?.nicheLabel;

  return (
    <header className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 md:p-5">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-slate-400">
            {isDemo ? "Demo Workspace" : "Creator Profile"}
          </p>
          <p className="mt-1 text-sm font-semibold text-white">
            {displayName}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {platformLabel ? (
              <span className="rounded-full border border-cyan-300/40 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-200">
                {platformLabel}
              </span>
            ) : null}
            {nicheLabel ? (
              <span className="rounded-full border border-indigo-300/30 bg-indigo-400/10 px-3 py-1 text-xs font-medium text-indigo-100">
                {nicheLabel}
              </span>
            ) : null}
            {isProfileIncomplete && !isDemo ? (
              <button
                type="button"
                onClick={() => router.push("/dashboard/settings")}
                className="rounded-full border border-amber-300/30 bg-amber-400/10 px-3 py-1 text-xs font-medium text-amber-100 transition hover:bg-amber-400/20"
              >
                Complete profile →
              </button>
            ) : null}
            <span className="rounded-full border border-emerald-300/30 bg-emerald-400/10 px-3 py-1 text-xs font-medium text-emerald-100">
              {getVoiceConfidenceLabel(dnaConfidenceScore)}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {user ? (
            <>
              <button
                type="button"
                onClick={() => router.push("/dashboard/settings")}
                className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/10"
              >
                Settings
              </button>
              <button
                type="button"
                onClick={() => void handleLogout()}
                className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/10"
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link
                href="/auth/login"
                className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/10"
              >
                Sign In
              </Link>
              <Link
                href="/auth/signup"
                className="rounded-xl bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-cyan-300"
              >
                Start Free
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
