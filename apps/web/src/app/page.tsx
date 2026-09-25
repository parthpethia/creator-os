"use client";

import Link from "next/link";
import { ArrowRight, FileText, LineChart, Mic2, Search, ShieldCheck, Sparkles } from "lucide-react";
import { Logo } from "../components/brand/logo";
import { ThemeToggle } from "../components/brand/theme-toggle";
import { trackFunnelEvent } from "../lib/funnel";

const steps = [
  [FileText, "01", "Add past content", "Paste a script or upload a transcript when you are ready."],
  [Search, "02", "Pick a fitting topic", "Use your history and current ideas to choose what to make next."],
  [Mic2, "03", "Draft and review", "Create a script, test the hook, and edit every word before you record."],
  [LineChart, "04", "Learn from results", "Add real performance only when there is enough evidence to learn from it."],
] as const;

function PreviewLink({ className, children }: { className: string; children: React.ReactNode }) {
  return <Link href="/preview" onClick={() => trackFunnelEvent("homepage_cta_clicked", { surface: "homepage" })} className={className}>{children}</Link>;
}

export default function HomePage() {
  return (
    <main className="min-h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[38rem] overflow-hidden">
        <div className="absolute left-1/2 top-[-20rem] h-[44rem] w-[44rem] -translate-x-1/2 rounded-full bg-cyan-400/20 blur-[120px] dark:bg-cyan-500/15" />
        <div className="absolute right-[-8rem] top-[12rem] h-80 w-80 rounded-full bg-indigo-500/15 blur-[100px]" />
      </div>
      <header className="border-b border-slate-200/80 bg-white/80 backdrop-blur dark:border-white/10 dark:bg-slate-950/75">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 sm:px-6">
          <Logo asLink href="/" height={44} priority />
          <nav aria-label="Primary" className="hidden items-center gap-6 text-sm text-slate-600 dark:text-slate-300 md:flex"><a className="focus-ring hover:text-slate-950 dark:hover:text-white" href="#how-it-works">How it works</a><a className="focus-ring hover:text-slate-950 dark:hover:text-white" href="#privacy">Your data</a></nav>
          <div className="flex items-center gap-2 sm:gap-3"><ThemeToggle /><Link href="/auth/login" className="focus-ring hidden rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-white/10 sm:inline-flex">Log in</Link><PreviewLink className="focus-ring inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-4 py-2.5 text-sm font-bold text-slate-950 shadow-lg shadow-cyan-500/20 transition hover:bg-cyan-300">Try the preview <ArrowRight className="h-4 w-4" /></PreviewLink></div>
        </div>
      </header>
      <section className="mx-auto grid max-w-7xl gap-12 px-5 pb-16 pt-16 sm:px-6 md:pb-24 md:pt-24 lg:grid-cols-[1.02fr_.98fr] lg:items-center lg:gap-16">
        <div>
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1.5 text-xs font-semibold text-cyan-800 dark:text-cyan-200"><Sparkles className="h-3.5 w-3.5" /> For video creators with a back catalogue</div>
          <h1 className="mt-6 max-w-3xl text-4xl font-extrabold tracking-tight text-slate-950 dark:text-white sm:text-5xl lg:text-6xl">Write the next script in a voice your audience already knows.</h1>
          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-slate-600 dark:text-slate-300">CreatorOS helps creators turn past videos into a practical writing system: find a fitting idea, draft a clearer script, and learn from real performance over time.</p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row"><PreviewLink className="focus-ring inline-flex items-center justify-center gap-2 rounded-xl bg-slate-950 px-5 py-3.5 text-sm font-bold text-white shadow-xl transition hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200">See a sample outcome <ArrowRight className="h-4 w-4" /></PreviewLink><Link href="#how-it-works" className="focus-ring inline-flex items-center justify-center rounded-xl border border-slate-300 bg-white px-5 py-3.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-white/15 dark:bg-white/5 dark:text-slate-200 dark:hover:bg-white/10">How it works</Link></div>
          <p className="mt-4 text-xs leading-relaxed text-slate-500 dark:text-slate-400">The preview uses fictional sample content. Nothing you type there is analysed or saved.</p>
        </div>
        <section aria-label="Sample CreatorOS outcome" className="relative overflow-hidden rounded-3xl border border-slate-200 bg-slate-950 p-5 text-slate-100 shadow-2xl shadow-slate-950/20 sm:p-7 dark:border-white/10">
          <div className="absolute -right-12 -top-12 h-44 w-44 rounded-full bg-cyan-400/20 blur-3xl" />
          <div className="relative flex items-center justify-between gap-4 border-b border-white/10 pb-4"><span className="rounded-full border border-amber-300/30 bg-amber-300/10 px-2.5 py-1 text-[11px] font-bold uppercase tracking-wide text-amber-200">Sample preview</span><span className="text-xs text-slate-400">Fictional creator</span></div>
          <div className="relative mt-6 grid gap-4">
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-4"><p className="text-[11px] font-bold uppercase tracking-[0.15em] text-cyan-300">Past content signal</p><p className="mt-2 text-sm leading-relaxed text-slate-200">“I test one workflow at a time, show the trade-off, then give viewers a next step they can actually use.”</p></div>
            <div className="rounded-2xl border border-cyan-400/25 bg-cyan-400/10 p-4"><p className="text-[11px] font-bold uppercase tracking-[0.15em] text-cyan-200">Fitting direction</p><p className="mt-2 text-sm font-semibold text-white">“The hidden cost of automating your whole workflow at once”</p></div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-4"><p className="text-[11px] font-bold uppercase tracking-[0.15em] text-violet-300">Improved opening</p><p className="mt-2 text-sm leading-relaxed text-slate-100">“The fastest way to make your workflow worse is to automate all of it before you have tested one useful step.”</p><p className="mt-3 text-xs text-slate-400">A demonstration of the kind of edit CreatorOS can help you make—not a claimed performance prediction.</p></div>
          </div>
          <PreviewLink className="focus-ring relative mt-5 inline-flex items-center gap-2 text-sm font-bold text-cyan-300 hover:text-cyan-200">Explore the interactive sample <ArrowRight className="h-4 w-4" /></PreviewLink>
        </section>
      </section>
      <section id="how-it-works" className="border-y border-slate-200 bg-white/70 py-16 dark:border-white/10 dark:bg-white/[0.025] md:py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-6"><p className="text-sm font-bold uppercase tracking-[0.16em] text-cyan-700 dark:text-cyan-300">A simple loop, not another prompt box</p><h2 className="mt-3 max-w-2xl text-3xl font-extrabold tracking-tight text-slate-950 dark:text-white md:text-4xl">Start with what you have made. Make the next thing better.</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{steps.map(([Icon, number, title, text]) => <article key={number} className="rounded-2xl border border-slate-200 bg-slate-50 p-5 dark:border-white/10 dark:bg-slate-950/50"><div className="flex items-center justify-between"><Icon className="h-5 w-5 text-cyan-600 dark:text-cyan-300" /><span className="text-xs font-black text-slate-400">{number}</span></div><h3 className="mt-6 text-base font-bold text-slate-950 dark:text-white">{title}</h3><p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{text}</p></article>)}</div>
        </div>
      </section>
      <section id="privacy" className="mx-auto grid max-w-7xl gap-8 px-5 py-16 sm:px-6 md:grid-cols-[.8fr_1.2fr] md:py-20">
        <div><div className="inline-flex rounded-full bg-emerald-400/10 px-3 py-1.5 text-xs font-bold text-emerald-700 dark:text-emerald-300"><ShieldCheck className="mr-2 h-3.5 w-3.5" /> Plain-language data note</div><h2 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-950 dark:text-white">Clear about where your work goes.</h2></div>
        <div className="grid gap-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"><p className="rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.04]"><strong className="text-slate-950 dark:text-white">Your account and workspace data:</strong> CreatorOS uses Supabase and a hosted API, so account details, saved scripts, and workspace records are processed outside your device.</p><p className="rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.04]"><strong className="text-slate-950 dark:text-white">AI requests:</strong> content used for generation or review is sent to the configured AI provider. Ollama is an optional local inference path; hosted providers process requests in their own services.</p><p className="rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.04]"><strong className="text-slate-950 dark:text-white">Costs and setup:</strong> a local Ollama setup can avoid per-request provider charges, but it is optional and requires your own compatible machine. Availability and provider pricing can change.</p><Link className="focus-ring w-fit font-semibold text-cyan-700 hover:text-cyan-900 dark:text-cyan-300 dark:hover:text-cyan-200" href="/privacy">Read the current Privacy notice <ArrowRight className="inline h-3.5 w-3.5" /></Link></div>
      </section>
      <section className="border-t border-slate-200 bg-slate-950 px-5 py-16 text-white dark:border-white/10 sm:px-6"><div className="mx-auto flex max-w-7xl flex-col justify-between gap-8 rounded-3xl border border-white/10 bg-white/[0.04] p-7 md:flex-row md:items-center md:p-10"><div><h2 className="text-2xl font-extrabold">See a useful result before you create an account.</h2><p className="mt-2 max-w-xl text-sm text-slate-300">Open the sample, explore the workflow, then sign up only when you want to keep going.</p></div><PreviewLink className="focus-ring inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-cyan-400 px-5 py-3.5 text-sm font-bold text-slate-950 transition hover:bg-cyan-300">Open the preview <ArrowRight className="h-4 w-4" /></PreviewLink></div><footer className="mx-auto mt-10 flex max-w-7xl flex-col gap-3 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between"><span>CreatorOS</span><div className="flex gap-4"><Link className="focus-ring hover:text-white" href="/terms">Terms</Link><Link className="focus-ring hover:text-white" href="/privacy">Privacy</Link><a className="focus-ring hover:text-white" href="https://github.com/parthpethia/creator-os/issues">Request a guided pilot</a></div></footer></section>
    </main>
  );
}
