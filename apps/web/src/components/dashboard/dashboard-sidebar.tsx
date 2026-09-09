"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useMemo } from "react";
import { Sparkles, Zap, ShieldCheck } from "lucide-react";

import { useUserContext } from "../../lib/auth/user-context";
import { useWorkspaceState } from "../../lib/hooks/useWorkspaceState";
import { getContinuityJson, getContinuityString } from "../../lib/continuity/storage";
import { dashboardNavItems } from "./dashboard-nav";
import { Logo } from "../brand/logo";

export function DashboardSidebar() {
  const pathname = usePathname();
  const { user } = useUserContext();
  const { workspaceState } = useWorkspaceState();
  const userId = user?.id ?? null;

  const isActive = (href: string) => pathname === href;

  const readiness = useMemo(() => {
    if (pathname === "/dashboard/demo") {
      return {
        readyCount: 4,
        total: 4,
        nextStep: "Alex Sharma workspace primed. (Demo)",
      };
    }

    if (!userId) {
      return {
        readyCount: 0,
        total: 4,
        nextStep: "Sign in to personalize your dashboard.",
      };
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

    const readyCount = [hasUploads, dnaReady, hasIdea, hasScript].filter(Boolean).length;

    const nextStep = !hasUploads
      ? "Upload scripts to train your voice."
      : !dnaReady
      ? "Run Creator DNA analysis."
      : !hasIdea
      ? "Discover your best next opportunity."
      : !hasScript
      ? "Generate a script to start shipping."
      : "All systems primed. Keep shipping.";

    return {
      readyCount,
      total: 4,
      nextStep,
    };
  }, [userId, workspaceState]);

  return (
    <aside className="w-full rounded-3xl border border-slate-200/80 bg-white/80 p-4 lg:w-72 lg:p-5 backdrop-blur-md dark:border-white/10 dark:bg-white/[0.04] shadow-sm dark:shadow-none transition-colors duration-200">
      <div className="mb-5 border-b border-slate-200/80 dark:border-white/10 pb-4">
        <div className="flex items-center justify-between">
          <Logo asLink href="/dashboard" height={46} showBadge badgeText="v2.0" priority />
        </div>
        <p className="mt-2 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
          The Closed-Loop Content Operating System.
        </p>
      </div>

      <nav className="space-y-1.5">
        {dashboardNavItems.map((item) => {
          const active = isActive(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`block rounded-2xl border px-3.5 py-2.5 transition ${
                active
                  ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-950 dark:text-white font-medium shadow-sm"
                  : item.isSpecial
                  ? "border-amber-400/30 bg-amber-500/10 text-amber-800 dark:text-amber-200 hover:bg-amber-500/20"
                  : "border-transparent text-slate-600 hover:border-slate-200 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:border-white/10 dark:hover:bg-white/5 dark:hover:text-white"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold">{item.label}</span>
                {item.badge && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider ${
                      item.isSpecial
                        ? "bg-amber-400 text-slate-950"
                        : "bg-cyan-400/20 text-cyan-700 dark:text-cyan-300"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400 truncate">{item.description}</p>
            </Link>
          );
        })}
      </nav>

      {/* System Readiness Box */}
      <div className="mt-6 rounded-2xl border border-slate-200/80 bg-slate-100/70 p-4 dark:border-white/10 dark:bg-slate-900/60">
        <div className="flex items-center justify-between">
          <p className="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-500 dark:text-slate-400">
            System Readiness
          </p>
          <span className="text-xs font-extrabold text-emerald-600 dark:text-emerald-300">
            {readiness.readyCount}/{readiness.total}
          </span>
        </div>
        <div className="mt-2 h-1.5 w-full rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-emerald-400 transition-all duration-500"
            style={{ width: `${(readiness.readyCount / readiness.total) * 100}%` }}
          />
        </div>
        <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400 leading-tight">{readiness.nextStep}</p>
      </div>
    </aside>
  );
}
