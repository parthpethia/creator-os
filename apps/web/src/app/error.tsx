"use client";

import { Logo } from "../components/brand/logo";

type GlobalErrorProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function GlobalError({ error, reset }: GlobalErrorProps) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 dark:bg-slate-950 p-6 text-slate-900 dark:text-slate-100 md:p-10 transition-colors duration-200">
        <section className="mx-auto w-full max-w-2xl rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:bg-white/[0.04] p-6 shadow-xl dark:shadow-none md:p-8">
          <div className="mb-4">
            <Logo height={42} priority />
          </div>
          <p className="text-xs uppercase tracking-[0.16em] text-slate-500 dark:text-slate-400">CreatorOS Runtime Guard</p>
          <h1 className="mt-2 text-2xl font-semibold text-slate-900 dark:text-white md:text-3xl">Something interrupted your session</h1>
          <p className="mt-3 text-sm text-slate-600 dark:text-slate-300 md:text-base">
            CreatorOS hit an unexpected UI error. Your continuity data is still preserved.
          </p>
          <p className="mt-4 rounded-lg border border-rose-300/30 bg-rose-400/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-100">
            {error.message}
          </p>
          <button
            type="button"
            onClick={reset}
            className="mt-5 inline-flex rounded-xl bg-cyan-400 dark:bg-white px-5 py-3 text-sm font-semibold text-slate-950 transition hover:opacity-90 shadow"
          >
            Restore Session
          </button>
        </section>
      </body>
    </html>
  );
}
