import type { ReactNode } from "react";
import { Logo } from "../brand/logo";
import { ThemeToggle } from "../brand/theme-toggle";

type AuthShellProps = {
  eyebrow: string;
  title: string;
  subtitle: string;
  trustPoints?: string[];
  footerNote?: string;
  children: ReactNode;
};

export function AuthShell({ eyebrow, title, subtitle, trustPoints = [], footerNote, children }: AuthShellProps) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors duration-200">
      {/* Dynamic Background Gradients */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-[-14rem] h-[36rem] w-[36rem] -translate-x-1/2 rounded-full bg-indigo-500/10 dark:bg-indigo-500/20 blur-3xl" />
        <div className="absolute right-[-8rem] top-[7rem] h-[21rem] w-[21rem] rounded-full bg-cyan-400/10 dark:bg-cyan-400/15 blur-3xl" />
      </div>

      <div className="mx-auto flex min-h-screen max-w-6xl items-center px-6 py-12 md:px-10">
        <section className="relative w-full rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-white/[0.04] p-6 shadow-xl dark:shadow-none backdrop-blur md:p-10">
          <div className="absolute right-6 top-6">
            <ThemeToggle />
          </div>

          <div className="grid gap-10 lg:grid-cols-[1.1fr_0.9fr] lg:items-start">
            <div>
              <div className="mb-6">
                <Logo asLink href="/" height={52} priority />
              </div>
              <p className="text-xs uppercase tracking-[0.18em] text-slate-500 dark:text-slate-400">{eyebrow}</p>
              <h1 className="mt-3 text-3xl font-semibold leading-tight text-slate-900 dark:text-white md:text-4xl">{title}</h1>
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-600 dark:text-slate-300 md:text-base">{subtitle}</p>

              {trustPoints.length > 0 ? (
                <ul className="mt-6 space-y-3">
                  {trustPoints.map((point) => (
                    <li key={point} className="flex items-start gap-3 text-sm text-slate-600 dark:text-slate-300">
                      <span className="mt-1 h-2 w-2 rounded-full bg-cyan-400" />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              ) : null}

              {footerNote ? <p className="mt-6 text-xs text-slate-500 dark:text-slate-400">{footerNote}</p> : null}
            </div>
            <div>{children}</div>
          </div>
        </section>
      </div>
    </main>
  );
}
