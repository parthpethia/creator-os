"use client";

type GlobalErrorProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function GlobalError({ error, reset }: GlobalErrorProps) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 p-6 text-slate-100 md:p-10">
        <section className="mx-auto w-full max-w-2xl rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
          <p className="text-xs uppercase tracking-[0.16em] text-slate-400">CreatorOS Runtime Guard</p>
          <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">Something interrupted your session</h1>
          <p className="mt-3 text-sm text-slate-300 md:text-base">
            CreatorOS hit an unexpected UI error. Your continuity data is still preserved.
          </p>
          <p className="mt-4 rounded-lg border border-rose-300/30 bg-rose-400/10 px-3 py-2 text-xs text-rose-100">
            {error.message}
          </p>
          <button
            type="button"
            onClick={reset}
            className="mt-5 inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Restore Session
          </button>
        </section>
      </body>
    </html>
  );
}
