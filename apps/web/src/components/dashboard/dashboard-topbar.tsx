"use client";

import { useRouter } from "next/navigation";

import { useUserContext } from "../../lib/auth/user-context";

export function DashboardTopbar() {
  const router = useRouter();
  const { user, signOut } = useUserContext();

  const handleLogout = async () => {
    await signOut();
    router.push("/auth/login");
  };

  return (
    <header className="rounded-2xl border border-white/10 bg-white/[0.04] p-4 md:p-5">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Creator Profile</p>
          <p className="mt-1 text-sm font-semibold text-white">{user?.email ?? "Creator"}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-cyan-300/40 bg-cyan-400/10 px-3 py-1 text-xs font-medium text-cyan-200">
              YouTube
            </span>
            <span className="rounded-full border border-indigo-300/30 bg-indigo-400/10 px-3 py-1 text-xs font-medium text-indigo-100">
              Productivity
            </span>
            <span className="rounded-full border border-emerald-300/30 bg-emerald-400/10 px-3 py-1 text-xs font-medium text-emerald-100">
              Voice Confidence: High
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="rounded-xl border border-white/10 bg-slate-900/80 px-4 py-2 text-sm text-slate-400">
            Search scripts, opportunities, and DNA signals...
          </div>
          <button
            type="button"
            className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/10"
          >
            Notifications (2)
          </button>
          <button
            type="button"
            onClick={() => void handleLogout()}
            className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/10"
          >
            Logout
          </button>
        </div>
      </div>
    </header>
  );
}
