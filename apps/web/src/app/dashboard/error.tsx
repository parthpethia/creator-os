"use client";

import Link from "next/link";

type DashboardErrorProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function DashboardError({ error, reset }: DashboardErrorProps) {
  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-rose-300/20 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">
          CreatorOS Dashboard Guard
        </p>
        <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">
          Something went wrong
        </h1>
        <p className="mt-3 text-sm text-slate-300 md:text-base">
          An error occurred while loading this dashboard section. Your data and
          continuity state are preserved.
        </p>
        <p className="mt-4 rounded-lg border border-rose-300/30 bg-rose-400/10 px-3 py-2 text-xs text-rose-100">
          {error.message}
        </p>
        <div className="mt-5 flex flex-col items-start gap-3 sm:flex-row">
          <button
            type="button"
            onClick={reset}
            className="inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Retry
          </button>
          <Link
            href="/dashboard"
            className="inline-flex rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10"
          >
            Back to Dashboard Home
          </Link>
        </div>
      </section>
    </div>
  );
}
