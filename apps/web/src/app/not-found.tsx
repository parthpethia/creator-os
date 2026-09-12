import Link from "next/link";
import { Logo } from "../components/brand/logo";

export default function NotFound() {
  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors duration-200">
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-[-16rem] h-[40rem] w-[40rem] -translate-x-1/2 rounded-full bg-indigo-500/10 dark:bg-indigo-500/20 blur-3xl" />
        <div className="absolute right-[-6rem] top-[8rem] h-[24rem] w-[24rem] rounded-full bg-cyan-400/10 dark:bg-cyan-400/15 blur-3xl" />
      </div>

      <section className="mx-auto w-full max-w-2xl rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-white/[0.04] p-8 text-center shadow-xl dark:shadow-none backdrop-blur md:p-12">
        <div className="flex justify-center mb-6">
          <Logo asLink href="/" height={48} priority />
        </div>
        <h1 className="mt-4 text-5xl font-semibold text-slate-900 dark:text-white">404</h1>
        <p className="mt-3 text-lg text-slate-700 dark:text-slate-300">Page not found</p>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
          The page you&apos;re looking for doesn&apos;t exist or has been moved.
        </p>
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <Link
            href="/dashboard"
            className="inline-flex items-center justify-center rounded-xl bg-cyan-400 dark:bg-white px-7 py-3 text-sm font-semibold text-slate-950 transition hover:opacity-90 shadow"
          >
            Go to Dashboard
          </Link>
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-xl border border-slate-200 dark:border-white/20 bg-slate-100 dark:bg-white/5 px-7 py-3 text-sm font-semibold text-slate-700 dark:text-slate-100 transition hover:bg-slate-200 dark:hover:bg-white/10"
          >
            Back to Home
          </Link>
        </div>
      </section>
    </main>
  );
}
