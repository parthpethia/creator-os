import Link from "next/link";

export default function NotFound() {
  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-950 text-slate-100">
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-[-16rem] h-[40rem] w-[40rem] -translate-x-1/2 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="absolute right-[-6rem] top-[8rem] h-[24rem] w-[24rem] rounded-full bg-cyan-400/15 blur-3xl" />
      </div>

      <section className="mx-auto w-full max-w-2xl rounded-2xl border border-white/10 bg-white/[0.04] p-8 text-center md:p-12">
        <p className="text-xs uppercase tracking-[0.18em] text-slate-400">CreatorOS</p>
        <h1 className="mt-4 text-5xl font-semibold text-white">404</h1>
        <p className="mt-3 text-lg text-slate-300">Page not found</p>
        <p className="mt-2 text-sm text-slate-400">
          The page you're looking for doesn't exist or has been moved.
        </p>
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <Link
            href="/dashboard"
            className="inline-flex items-center justify-center rounded-xl bg-white px-7 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Go to Dashboard
          </Link>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/5 px-7 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10"
          >
            Back to Home
          </Link>
        </div>
      </section>
    </main>
  );
}
