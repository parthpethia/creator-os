"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useMemo } from "react";

import { useUserContext } from "../../lib/auth/user-context";
import { getContinuityJson, getContinuityString } from "../../lib/continuity/storage";
import { dashboardNavItems } from "./dashboard-nav";

export function DashboardSidebar() {
  const pathname = usePathname();
  const { user } = useUserContext();
  const userId = user?.id ?? null;

  const isActive = (href: string) => pathname === href;

  const readiness = useMemo(() => {
    if (!userId) {
      return {
        readyCount: 0,
        total: 4,
        nextStep: "Sign in to personalize your dashboard.",
      };
    }

    const uploadState = getContinuityJson<{ confirmed_script_count?: unknown }>(userId, "upload-onboarding");
    const confirmed = uploadState?.confirmed_script_count;
    const hasUploads = typeof confirmed === "number" ? confirmed > 0 : Boolean(uploadState);

    const dnaReady = getContinuityString(userId, "dna-ready") === "true";
    const hasIdea = Boolean(getContinuityJson(userId, "selected-idea"));
    const hasScript = Boolean(getContinuityJson(userId, "generated-script"));

    const readyCount = [hasUploads, dnaReady, hasIdea, hasScript].filter(Boolean).length;

    const nextStep = !hasUploads
      ? "Upload scripts to start building your continuity."
      : !dnaReady
        ? "Run Creator DNA analysis to unlock your voice profile."
        : !hasIdea
          ? "Generate ideas to lock in your best next move."
          : !hasScript
            ? "Generate a script to start shipping drafts."
            : "All systems primed. Keep shipping.";

    return {
      readyCount,
      total: 4,
      nextStep,
    };
  }, [userId]);

  return (
    <aside className="w-full rounded-2xl border border-white/10 bg-white/[0.04] p-4 lg:w-72 lg:p-5">
      <div className="mb-5 border-b border-white/10 pb-4">
        <p className="text-xs uppercase tracking-[0.18em] text-slate-400">CreatorOS</p>
        <p className="mt-2 text-sm font-semibold text-white">Creator Intelligence OS</p>
        <p className="mt-2 text-xs leading-relaxed text-slate-400">
          Strategic command center for voice, ideas, and script performance.
        </p>
      </div>

      <nav className="space-y-2">
        <Link
          href="/dashboard"
          className={`block rounded-xl border px-4 py-3 text-sm font-medium transition ${
            isActive("/dashboard")
              ? "border-cyan-300/40 bg-cyan-400/10 text-white"
              : "border-white/10 bg-slate-900/70 text-slate-100 hover:border-white/20"
          }`}
        >
          Dashboard Home
        </Link>
        {dashboardNavItems.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`block rounded-xl border px-4 py-3 text-sm font-medium transition ${
              isActive(item.href)
                ? "border-cyan-300/40 bg-cyan-400/10 text-white"
                : "border-transparent text-slate-300 hover:border-white/10 hover:bg-white/5 hover:text-white"
            }`}
          >
            <p>{item.label}</p>
            <p className="mt-1 text-xs text-slate-400">{item.description}</p>
          </Link>
        ))}
      </nav>

      <div className="mt-5 rounded-xl border border-white/10 bg-slate-900/60 p-4">
        <p className="text-xs uppercase tracking-[0.14em] text-slate-400">System Readiness</p>
        <p className="mt-2 text-sm font-medium text-white">
          {readiness.readyCount}/{readiness.total} modules primed
        </p>
        <p className="mt-1 text-xs text-slate-400">{readiness.nextStep}</p>
      </div>
    </aside>
  );
}
