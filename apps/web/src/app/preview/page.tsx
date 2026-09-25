"use client";

import Link from "next/link";
import { ArrowRight, Check, ChevronLeft, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import { Logo } from "../../components/brand/logo";
import { ThemeToggle } from "../../components/brand/theme-toggle";
import { trackFunnelEvent } from "../../lib/funnel";

const sample = {
  source: "I test one workflow at a time, name the trade-off, then give viewers a next step they can use today.",
  direction: "The hidden cost of automating your whole workflow at once",
  opening: "The fastest way to make your workflow worse is to automate all of it before you have tested one useful step.",
};

export default function PreviewPage() {
  const [step, setStep] = useState(0);

  useEffect(() => {
    trackFunnelEvent("preview_started", { surface: "preview", method: "sample" });
  }, []);

  const finish = () => {
    setStep(2);
    trackFunnelEvent("preview_completed", { surface: "preview", method: "sample" });
  };

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur dark:border-white/10 dark:bg-slate-950/80">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-4 sm:px-6">
          <Logo asLink href="/" height={42} priority />
          <ThemeToggle />
        </div>
      </header>
      <div className="mx-auto max-w-5xl px-5 py-10 sm:px-6 md:py-16">
        <Link href="/" className="focus-ring inline-flex items-center gap-1 text-sm font-semibold text-slate-600 hover:text-slate-950 dark:text-slate-300 dark:hover:text-white"><ChevronLeft className="h-4 w-4" /> Back home</Link>
        <div className="mt-7 grid gap-8 lg:grid-cols-[.72fr_1.28fr] lg:items-start">
          <aside>
            <span className="inline-flex rounded-full border border-amber-400/30 bg-amber-400/10 px-3 py-1.5 text-xs font-bold uppercase tracking-wide text-amber-700 dark:text-amber-200">Interactive sample</span>
            <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-slate-950 dark:text-white">See the workflow before you sign up.</h1>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300">This is fictional content, not analysis of your channel. We do not save or process any text on this page.</p>
            <ol className="mt-7 space-y-3 text-sm">
              {["A past-content signal", "A focused script direction", "A sharper opening"].map((label, index) => <li key={label} className={`flex items-center gap-3 ${step >= index ? "text-slate-950 dark:text-white" : "text-slate-400"}`}><span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${step >= index ? "bg-cyan-400 text-slate-950" : "bg-slate-200 dark:bg-white/10"}`}>{step > index ? <Check className="h-3.5 w-3.5" /> : index + 1}</span>{label}</li>)}
            </ol>
          </aside>
          <section className="overflow-hidden rounded-3xl border border-slate-200 bg-white p-5 shadow-xl dark:border-white/10 dark:bg-slate-900/70 sm:p-7">
            {step === 0 ? <><p className="text-xs font-bold uppercase tracking-[0.15em] text-cyan-700 dark:text-cyan-300">Sample past-content signal</p><blockquote className="mt-4 border-l-2 border-cyan-400 pl-4 text-xl font-semibold leading-relaxed text-slate-900 dark:text-white">“{sample.source}”</blockquote><p className="mt-6 text-sm text-slate-500 dark:text-slate-400">CreatorOS would look for repeatable choices like these across your own content after you add it to your workspace.</p><button onClick={() => setStep(1)} className="focus-ring mt-7 inline-flex items-center gap-2 rounded-xl bg-slate-950 px-4 py-3 text-sm font-bold text-white dark:bg-white dark:text-slate-950">Show a fitting direction <ArrowRight className="h-4 w-4" /></button></> : null}
            {step === 1 ? <><p className="text-xs font-bold uppercase tracking-[0.15em] text-cyan-700 dark:text-cyan-300">Sample direction</p><div className="mt-4 rounded-2xl border border-cyan-400/30 bg-cyan-400/10 p-5"><p className="text-lg font-bold text-slate-950 dark:text-white">{sample.direction}</p><p className="mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300">It keeps the sample creator’s practical, trade-off-first point of view. It is an illustrative choice, not a score or forecast.</p></div><button onClick={finish} className="focus-ring mt-7 inline-flex items-center gap-2 rounded-xl bg-slate-950 px-4 py-3 text-sm font-bold text-white dark:bg-white dark:text-slate-950">Show the improved opening <ArrowRight className="h-4 w-4" /></button></> : null}
            {step === 2 ? <><p className="text-xs font-bold uppercase tracking-[0.15em] text-cyan-700 dark:text-cyan-300">Sample improvement</p><p className="mt-4 text-2xl font-bold leading-relaxed text-slate-950 dark:text-white">“{sample.opening}”</p><div className="mt-6 rounded-2xl border border-emerald-400/30 bg-emerald-400/10 p-4 text-sm text-slate-700 dark:text-slate-200"><Sparkles className="mr-2 inline h-4 w-4 text-emerald-600 dark:text-emerald-300" />Save your own voice, topics, and drafts in a private workspace.</div><Link href="/auth/signup" onClick={() => trackFunnelEvent("signup_started", { surface: "preview", method: "email" })} className="focus-ring mt-7 inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-4 py-3 text-sm font-bold text-slate-950">Create an account to continue <ArrowRight className="h-4 w-4" /></Link></> : null}
          </section>
        </div>
      </div>
    </main>
  );
}
