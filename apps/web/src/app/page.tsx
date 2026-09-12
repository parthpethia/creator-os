"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  ArrowRight,
  TrendingUp,
  Brain,
  Layers,
  FileText,
  ShieldCheck,
  Zap,
  CheckCircle2,
  XCircle,
  BarChart3,
  RefreshCw,
  HelpCircle,
  Sliders,
  ChevronDown,
} from "lucide-react";

import { Logo } from "../components/brand/logo";
import { ThemeToggle } from "../components/brand/theme-toggle";

export default function HomePage() {
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const [interactiveHookFixed, setInteractiveHookFixed] = useState(false);

  const faqs = [
    {
      q: "How does CreatorOS learn my voice without sounding like ChatGPT?",
      a: "CreatorOS ingests your actual past content (PDFs, scripts, YouTube transcripts), extracts your signature rhetorical devices, sentence length distributions, contrarian vocabulary, and negative rules (words you never say). Generations are scored against your baseline with measurable DNA fidelity scores.",
    },
    {
      q: "Does CreatorOS work completely free without expensive API keys?",
      a: "Yes! CreatorOS is built free-first. You can connect your local Ollama instance (Llama 3.2, Qwen) at ₹0 / $0 spend with zero external data sharing, or connect a free hosted Groq tier key. Paid cloud models (OpenAI, Anthropic, Gemini) are optional BYOK.",
    },
    {
      q: "How is Opportunity Intelligence different from a random prompt generator?",
      a: "Prompt generators create generic brainstorm lists with zero context. CreatorOS identifies opportunities by cross-referencing external trend momentum with your historical audience resonance and Creator DNA. Every opportunity explains WHAT, WHY NOW, and WHY YOU with an explainable 0-100 score.",
    },
    {
      q: "How does the closed-loop performance feedback work?",
      a: "When you publish or record a script, performance signals (retention curve, reach, engagement) are attributed back to the script's hook style and topic. When a pattern wins (e.g. question hooks outperforming by 31%), CreatorOS surfaces the insight and offers a verified update to your Creator DNA.",
    },
  ];

  return (
    <main className="relative min-h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors duration-200">
      {/* Background ambient lighting */}
      <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
        <div className="absolute left-1/2 top-[-14rem] h-[44rem] w-[50rem] -translate-x-1/2 rounded-full bg-cyan-500/10 dark:bg-cyan-500/15 blur-[120px]" />
        <div className="absolute right-[-8rem] top-[14rem] h-[28rem] w-[28rem] rounded-full bg-indigo-500/10 dark:bg-indigo-500/15 blur-[100px]" />
        <div className="absolute left-[-10rem] top-[36rem] h-[26rem] w-[26rem] rounded-full bg-fuchsia-500/10 blur-[100px]" />
        <div className="absolute right-[-4rem] top-[80rem] h-[32rem] w-[32rem] rounded-full bg-cyan-600/10 blur-[120px]" />
      </div>

      {/* Top Navigation */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-slate-950/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <Logo asLink href="/" height={46} showBadge badgeText="Free-First AI" priority />
          </div>

          <div className="hidden items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300 md:flex">
            <a href="#creator-dna" className="transition hover:text-slate-950 dark:hover:text-white">
              Creator DNA
            </a>
            <a href="#opportunity" className="transition hover:text-slate-950 dark:hover:text-white">
              Opportunities
            </a>
            <a href="#script-studio" className="transition hover:text-slate-950 dark:hover:text-white">
              Script Studio
            </a>
            <a href="#closed-loop" className="transition hover:text-slate-950 dark:hover:text-white">
              Closed Loop
            </a>
            <a href="#faq" className="transition hover:text-slate-950 dark:hover:text-white">
              FAQ
            </a>
          </div>

          <div className="flex items-center gap-3">
            <ThemeToggle />
            <Link
              href="/dashboard/demo"
              className="hidden rounded-xl border border-indigo-400/40 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-700 dark:text-indigo-200 transition hover:bg-indigo-500/20 sm:inline-flex"
            >
              5-Min VC Demo
            </Link>
            <Link
              href="/auth/signup"
              className="rounded-xl bg-cyan-400 dark:bg-white px-4 py-2 text-xs font-semibold text-slate-950 shadow transition hover:opacity-90"
            >
              Start Free
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-6xl px-6 pb-20 pt-20 md:pt-28">
        <div className="mx-auto max-w-4xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-4 py-1.5 text-xs font-medium text-cyan-700 dark:text-cyan-300 backdrop-blur-sm">
            <Sparkles className="h-3.5 w-3.5" />
            <span>The Closed-Loop Content Operating System</span>
          </div>

          <h1 className="mt-8 text-balance text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white md:text-6xl lg:text-7xl">
            Your AI operating system <span className="bg-gradient-to-r from-cyan-500 via-indigo-500 to-purple-500 dark:from-cyan-300 dark:via-indigo-200 dark:to-purple-300 bg-clip-text text-transparent">for content.</span>
          </h1>

          <p className="mx-auto mt-6 max-w-3xl text-pretty text-base leading-relaxed text-slate-600 dark:text-slate-300 md:text-xl">
            CreatorOS learns your voice, understands what your audience responds to, finds your next opportunities, and helps turn them into content.
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
            <Link
              href="/auth/signup"
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-900 text-white shadow-xl hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200 dark:shadow-white/10 px-8 py-4 text-sm font-bold transition sm:w-auto"
            >
              <span>Start Creating Free</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/dashboard/demo"
              className="flex w-full items-center justify-center gap-2 rounded-2xl border border-slate-300 bg-white/80 text-slate-800 shadow-sm hover:bg-slate-100 dark:border-white/20 dark:bg-white/5 dark:text-white dark:hover:bg-white/10 dark:shadow-none px-8 py-4 text-sm font-semibold backdrop-blur transition sm:w-auto"
            >
              <Zap className="h-4 w-4 text-amber-500 dark:text-amber-400" />
              <span>See How It Works (5-Min Demo)</span>
            </Link>
          </div>

          <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
            ₹0 local Ollama inference supported &middot; No credit card required &middot; Tenant isolated
          </p>
        </div>

        {/* Hero Interactive UI Preview: Today's High Opportunity */}
        <div className="mx-auto mt-16 max-w-4xl">
          <div className="overflow-hidden rounded-3xl border border-white/15 bg-slate-900/80 p-6 shadow-2xl backdrop-blur-xl md:p-8">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div className="flex items-center gap-2.5">
                <span className="flex h-2.5 w-2.5 rounded-full bg-emerald-400 animate-pulse" />
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-300">
                  Today&apos;s Opportunity
                </span>
              </div>
              <span className="rounded-full border border-emerald-400/40 bg-emerald-400/10 px-3 py-1 text-xs font-bold text-emerald-200">
                Score: 94/100
              </span>
            </div>

            <div className="mt-6 flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
              <div className="space-y-3">
                <span className="inline-block rounded-lg bg-indigo-500/20 px-2.5 py-1 text-[11px] font-semibold text-indigo-300 uppercase tracking-wider">
                  Contrarian Reframe &middot; YouTube Short
                </span>
                <h3 className="text-xl font-bold text-white md:text-2xl">
                  &ldquo;Why most creators are using AI incorrectly&rdquo;
                </h3>
                <p className="text-xs leading-relaxed text-slate-300">
                  <span className="font-semibold text-cyan-300">Why this fits you: </span>
                  Your audience repeatedly engages with your contrarian AI and developer workflow posts.
                </p>
              </div>

              <Link
                href="/dashboard/demo"
                className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-cyan-400 px-6 py-3 text-xs font-bold text-slate-950 shadow-md transition hover:bg-cyan-300"
              >
                <span>Create This</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            {/* Score matrix breakdown */}
            <div className="mt-6 grid grid-cols-2 gap-3 border-t border-white/10 pt-6 sm:grid-cols-4">
              <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
                <p className="text-[10px] uppercase tracking-wider text-slate-400">Creator Fit</p>
                <p className="mt-1 text-lg font-bold text-emerald-300">94%</p>
              </div>
              <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
                <p className="text-[10px] uppercase tracking-wider text-slate-400">Audience Fit</p>
                <p className="mt-1 text-lg font-bold text-cyan-300">91%</p>
              </div>
              <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
                <p className="text-[10px] uppercase tracking-wider text-slate-400">Momentum</p>
                <p className="mt-1 text-lg font-bold text-indigo-300">88%</p>
              </div>
              <div className="rounded-xl border border-white/5 bg-slate-950/60 p-3 text-center">
                <p className="text-[10px] uppercase tracking-wider text-slate-400">Originality</p>
                <p className="mt-1 text-lg font-bold text-purple-300">84%</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 2: Creator DNA */}
      <section id="creator-dna" className="mx-auto max-w-6xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <div className="grid gap-12 lg:grid-cols-2 lg:items-center">
          <div className="space-y-4">
            <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-700 dark:text-cyan-400">
              A High-Status Intellectual Asset
            </span>
            <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white md:text-5xl">
              Creator DNA &mdash; <br />
              <span className="text-slate-500 dark:text-slate-400">Not generic system prompts.</span>
            </h2>
            <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300 md:text-base">
              Generic AI forgets everything the moment you close the tab. CreatorOS maps your tone, rhythm, negative constraints, and audience resonance into a structured profile that evolves with every published video.
            </p>
            <div className="space-y-3 pt-2">
              <div className="flex items-start gap-3">
                <ShieldCheck className="h-5 w-5 shrink-0 text-cyan-600 dark:text-cyan-400" />
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  <strong className="text-slate-900 dark:text-white">Strict Negative Constraints:</strong> AI is explicitly blocked from using forbidden clich&eacute;s like &ldquo;game-changer&rdquo; or &ldquo;guys&rdquo;.
                </p>
              </div>
              <div className="flex items-start gap-3">
                <Brain className="h-5 w-5 shrink-0 text-indigo-600 dark:text-indigo-400" />
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  <strong className="text-slate-900 dark:text-white">Evidence-Based Confidence:</strong> Real confidence scores based on ingested scripts, not fabricated numbers.
                </p>
              </div>
            </div>
          </div>

          {/* Real UI Preview: Creator DNA */}
          <div className="rounded-3xl border border-slate-200/80 dark:border-white/15 bg-white/90 dark:bg-slate-900/80 p-6 shadow-2xl backdrop-blur-xl md:p-8">
            <div className="flex items-center justify-between border-b border-slate-200/80 dark:border-white/10 pb-4">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">YOUR CREATOR DNA</p>
                <h4 className="text-lg font-bold text-slate-900 dark:text-white">Alex Sharma &middot; Tech & AI</h4>
              </div>
              <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-right">
                <p className="text-[10px] uppercase font-bold text-emerald-700 dark:text-emerald-300">Confidence</p>
                <p className="text-base font-bold text-emerald-800 dark:text-emerald-200">87%</p>
              </div>
            </div>

            <div className="mt-6 space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-[10px] uppercase font-bold tracking-wider text-slate-500 dark:text-slate-400">VOICE</p>
                  <p className="mt-1 font-medium text-slate-900 dark:text-white">Direct &middot; Conversational &middot; Analytical</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase font-bold tracking-wider text-slate-500 dark:text-slate-400">HOOK DNA</p>
                  <p className="mt-1 font-medium text-slate-900 dark:text-white">Questions &middot; Contrarian &middot; Curiosity gaps</p>
                </div>
              </div>

              <div>
                <p className="text-[10px] uppercase font-bold tracking-wider text-slate-500 dark:text-slate-400">CONTENT PILLARS</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {["AI Coding Tools", "Developer Productivity", "Full-Stack Architecture"].map((p) => (
                    <span key={p} className="rounded-md border border-slate-200 bg-slate-100 text-slate-700 dark:border-white/10 dark:bg-slate-950 dark:text-slate-300 px-2 py-0.5">
                      {p}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-[10px] uppercase font-bold tracking-wider text-slate-500 dark:text-slate-400">BRAND RULES</p>
                <div className="mt-1.5 space-y-1">
                  <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    <span>Always show real code within first 15s</span>
                  </div>
                  <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    <span>Keep hooks concise (&lt; 12 words)</span>
                  </div>
                  <div className="flex items-center gap-2 text-rose-700 dark:text-rose-300">
                    <XCircle className="h-3.5 w-3.5 shrink-0" />
                    <span>Avoid generic motivational language</span>
                  </div>
                  <div className="flex items-center gap-2 text-rose-700 dark:text-rose-300">
                    <XCircle className="h-3.5 w-3.5 shrink-0" />
                    <span>Never open with &ldquo;Hey guys&rdquo;</span>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200/80 bg-slate-100/80 dark:border-white/5 dark:bg-slate-950/60 p-3 text-[11px] text-slate-600 dark:text-slate-400">
                Based on: <strong className="text-slate-800 dark:text-slate-200">27 scripts</strong> &middot; <strong className="text-slate-800 dark:text-slate-200">14 videos</strong> &middot; <strong className="text-slate-800 dark:text-slate-200">8 performance signals</strong>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 3: Opportunity Intelligence */}
      <section id="opportunity" className="mx-auto max-w-6xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <div className="mx-auto max-w-3xl text-center">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-700 dark:text-cyan-400">
            Beyond Generic Brainstorms
          </span>
          <h2 className="mt-3 text-3xl font-extrabold text-slate-900 dark:text-white md:text-5xl">
            Opportunity Intelligence
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300 md:text-base">
            Every concept comes with strategic proof: What to make, why now is the moment, and why your audience will care.
          </p>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-2">
          {/* Card 1 */}
          <article className="rounded-3xl border border-slate-200/80 dark:border-white/15 bg-white/90 dark:bg-slate-900/70 p-6 space-y-4 backdrop-blur-md shadow-xl">
            <div className="flex items-start justify-between">
              <span className="rounded-lg bg-cyan-500/10 border border-cyan-500/30 px-2.5 py-1 text-[11px] font-bold text-cyan-700 dark:text-cyan-300">
                Score: 94/100
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">Viral Short-form</span>
            </div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              Why most developers are using AI coding assistants incorrectly
            </h3>
            <div className="space-y-2 rounded-xl border border-slate-200/80 dark:border-white/5 bg-slate-50 dark:bg-slate-950/60 p-4 text-xs">
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-cyan-700 dark:text-cyan-300">WHY NOW: </strong>
                AI coding tools are trending with 400% surge in adoption.
              </p>
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-indigo-700 dark:text-indigo-300">WHY YOU: </strong>
                Your audience historically engages 2.2x more on productivity teardowns.
              </p>
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-amber-700 dark:text-amber-300">THE ANGLE: </strong>
                &ldquo;The biggest mistake with Cursor isn&apos;t the prompt &mdash; it&apos;s the context window.&rdquo;
              </p>
            </div>
            <div className="flex items-center justify-between pt-2">
              <span className="text-xs text-slate-500 dark:text-slate-400">Execution: 3-step reframing</span>
              <Link
                href="/dashboard/demo"
                className="rounded-xl bg-slate-900 text-white hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200 px-3.5 py-1.5 text-xs font-semibold shadow-sm transition"
              >
                Create Script
              </Link>
            </div>
          </article>

          {/* Card 2 */}
          <article className="rounded-3xl border border-slate-200/80 dark:border-white/15 bg-white/90 dark:bg-slate-900/70 p-6 space-y-4 backdrop-blur-md shadow-xl">
            <div className="flex items-start justify-between">
              <span className="rounded-lg bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                Score: 91/100
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">Authority Long-form</span>
            </div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              The 3-Tier AI Stack I Use to Ship Production Apps at 3x Speed
            </h3>
            <div className="space-y-2 rounded-xl border border-slate-200/80 dark:border-white/5 bg-slate-50 dark:bg-slate-950/60 p-4 text-xs">
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-cyan-700 dark:text-cyan-300">WHY NOW: </strong>
                Multimodal reasoning models just dropped inference latency by 60%.
              </p>
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-indigo-700 dark:text-indigo-300">WHY YOU: </strong>
                Your 3-step framework posts outperform single-tip posts by 1.8x.
              </p>
              <p className="text-slate-600 dark:text-slate-300">
                <strong className="text-amber-700 dark:text-amber-300">THE ANGLE: </strong>
                &ldquo;Stop asking ChatGPT to write your entire app. Here is how senior engineers stack models.&rdquo;
              </p>
            </div>
            <div className="flex items-center justify-between pt-2">
              <span className="text-xs text-slate-500 dark:text-slate-400">Execution: Architecture teardown</span>
              <Link
                href="/dashboard/demo"
                className="rounded-xl bg-slate-900 text-white hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200 px-3.5 py-1.5 text-xs font-semibold shadow-sm transition"
              >
                Create Script
              </Link>
            </div>
          </article>
        </div>
      </section>

      {/* Section 4: Script Studio & Actionable Reviewer Demo */}
      <section id="script-studio" className="mx-auto max-w-6xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <div className="mx-auto max-w-3xl text-center">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-700 dark:text-cyan-400">
            The Hero Creation Workspace
          </span>
          <h2 className="mt-3 text-3xl font-extrabold text-slate-900 dark:text-white md:text-5xl">
            Script Studio &amp; Actionable Reviewer
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300 md:text-base">
            Compare A/B/C variants scored by DNA fidelity, then audit your hook before recording. Try the live interactive fix below:
          </p>
        </div>

        {/* Live Interactive Script Studio Demo */}
        <div className="mx-auto mt-12 max-w-5xl rounded-3xl border border-slate-200/80 dark:border-white/15 bg-white/90 dark:bg-slate-900/80 p-6 shadow-2xl backdrop-blur-xl md:p-8">
          {/* Variant Comparison Bar */}
          <div className="mb-6 rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-slate-950/60 p-4">
            <p className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-3">
              Generated Script Variants (A/B/C Comparison)
            </p>
            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              <div className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-slate-900 p-3">
                <p className="font-bold text-slate-900 dark:text-white">A &mdash; Your Signature Voice</p>
                <p className="mt-1 text-slate-500 dark:text-slate-400">DNA Fidelity: 96% &middot; Hook: 82%</p>
              </div>
              <div className="rounded-xl border border-cyan-500/40 bg-cyan-50 dark:bg-cyan-400/10 p-3 ring-1 ring-cyan-500/30">
                <div className="flex items-center justify-between">
                  <p className="font-bold text-cyan-800 dark:text-cyan-300">B &mdash; High Curiosity</p>
                  <span className="rounded-full bg-cyan-500 text-white dark:bg-cyan-400 dark:text-slate-950 text-[10px] font-extrabold px-2 py-0.5 shadow-sm">
                    Recommended
                  </span>
                </div>
                <p className="mt-1 text-cyan-700 dark:text-cyan-200">DNA Fidelity: 81% &middot; Hook: 94%</p>
              </div>
              <div className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-slate-900 p-3">
                <p className="font-bold text-slate-900 dark:text-white">C &mdash; Contrarian Reframe</p>
                <p className="mt-1 text-slate-500 dark:text-slate-400">DNA Fidelity: 78% &middot; Hook: 97%</p>
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            {/* Script Column */}
            <div className="lg:col-span-2 space-y-4">
              <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-slate-950/70 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-cyan-700 dark:text-cyan-400">Opening Hook</span>
                  <span className="text-xs text-slate-500 dark:text-slate-400">First 3 seconds</span>
                </div>
                <p className="text-sm font-semibold text-slate-900 dark:text-white">
                  {interactiveHookFixed
                    ? "The biggest mistake engineers make with Cursor isn't the prompt — it's the context window."
                    : "In this video I am going to explain how to use Cursor properly."}
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-slate-950/70 p-5 space-y-3">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">Narrative Body</span>
                <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  When you paste 500 lines into an LLM context, you dilute attention across boilerplate. Instead: pin interface signatures only, specify return types before code, and prompt for the test first.
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-slate-950/70 p-5 space-y-3">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">Call to Action</span>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  Save this video for your next sprint and test the context-first method today.
                </p>
              </div>
            </div>

            {/* AI Reviewer Actionable Column */}
            <div className="rounded-2xl border border-slate-200/80 dark:border-white/15 bg-slate-50/90 dark:bg-slate-950/90 p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-200/80 dark:border-white/10 pb-3">
                <span className="text-xs font-bold uppercase tracking-wider text-cyan-700 dark:text-cyan-300">AI Script Auditor</span>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-bold transition-all ${
                    interactiveHookFixed
                      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30"
                      : "bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30"
                  }`}
                >
                  Hook: {interactiveHookFixed ? "91% ↑" : "72%"}
                </span>
              </div>

              <div className="rounded-xl border border-slate-200/80 dark:border-white/10 bg-white dark:bg-slate-900/80 p-3.5 space-y-2 text-xs">
                <p className="font-semibold text-amber-700 dark:text-amber-300">Friction Identified:</p>
                <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                  {interactiveHookFixed
                    ? "✓ Hook now opens with an immediate consequence and curiosity gap."
                    : "The first sentence explains the topic before creating curiosity."}
                </p>

                <p className="font-semibold text-cyan-700 dark:text-cyan-300 pt-1">Actionable Fix:</p>
                <p className="text-slate-600 dark:text-slate-300 italic">
                  {interactiveHookFixed
                    ? "High retention pattern applied."
                    : "Open with a specific consequence instead of 'In this video'."}
                </p>

                <button
                  type="button"
                  onClick={() => setInteractiveHookFixed((prev) => !prev)}
                  className={`mt-2 w-full rounded-xl py-2 text-xs font-bold transition ${
                    interactiveHookFixed
                      ? "bg-slate-200 text-slate-800 hover:bg-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                      : "bg-cyan-500 text-white hover:bg-cyan-600 dark:bg-cyan-400 dark:text-slate-950 dark:hover:bg-cyan-300 shadow-sm"
                  }`}
                >
                  {interactiveHookFixed ? "Undo Fix (Revert to 72)" : "Apply Fix (Hook 72 → 91 ↑)"}
                </button>
              </div>

              <div className="rounded-xl border border-slate-200/80 dark:border-white/5 bg-slate-100/80 dark:bg-slate-900/40 p-3 text-[11px] text-slate-500 dark:text-slate-400 space-y-1">
                <div className="flex justify-between">
                  <span>Retention Risk:</span>
                  <span className="text-emerald-700 dark:text-emerald-400 font-semibold">Low</span>
                </div>
                <div className="flex justify-between">
                  <span>DNA Fidelity:</span>
                  <span className="text-indigo-700 dark:text-indigo-300 font-semibold">94%</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 5: Closed-Loop Flywheel */}
      <section id="closed-loop" className="mx-auto max-w-6xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <div className="mx-auto max-w-3xl text-center">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-700 dark:text-cyan-400">
            The Moat Narrative
          </span>
          <h2 className="mt-3 text-3xl font-extrabold text-slate-900 dark:text-white md:text-5xl">
            The Closed-Loop Flywheel
          </h2>
          <p className="mt-4 text-sm leading-relaxed text-slate-600 dark:text-slate-300 md:text-base">
            Every piece of published content feeds performance intelligence back into your Creator DNA.
          </p>
        </div>

        {/* Visual Flywheel Steps */}
        <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          {[
            { step: "1. UNDERSTAND", title: "Creator DNA", desc: "Maps voice, tone, rules, pillars." },
            { step: "2. DISCOVER", title: "Opportunities", desc: "Finds high-upside concepts." },
            { step: "3. CREATE", title: "Script Studio", desc: "Generates in your voice." },
            { step: "4. REVIEW", title: "AI Audit", desc: "Catches drop-off risks before record." },
            { step: "5. MEASURE", title: "Performance", desc: "Tracks views, retention, ctr." },
            { step: "6. LEARN", title: "DNA Evolution", desc: "Compounding creator intelligence." },
          ].map((item) => (
            <div
              key={item.step}
              className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/70 p-5 text-center shadow-sm transition hover:border-cyan-500/40 hover:bg-slate-50 dark:hover:bg-slate-900/90"
            >
              <span className="text-[10px] font-bold uppercase tracking-wider text-cyan-700 dark:text-cyan-400">
                {item.step}
              </span>
              <p className="mt-2 text-sm font-bold text-slate-900 dark:text-white">{item.title}</p>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Section 6: Competitive Frame */}
      <section className="mx-auto max-w-5xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <h2 className="text-center text-2xl font-bold text-slate-900 dark:text-white md:text-4xl">
          How CreatorOS Compares
        </h2>

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {/* Generic AI Box */}
          <div className="rounded-3xl border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-slate-950/60 p-6 space-y-4">
            <span className="rounded-md bg-slate-200/80 dark:bg-white/5 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:text-slate-400">
              Generic AI (ChatGPT, Claude, Wrappers)
            </span>
            <div className="space-y-3 pt-2 text-xs text-slate-600 dark:text-slate-400">
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-rose-500 dark:text-rose-400" />
                <span>One-way prompt-to-text with zero historical memory</span>
              </div>
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-rose-500 dark:text-rose-400" />
                <span>Sounds like generic internet consensus, not your voice</span>
              </div>
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-rose-500 dark:text-rose-400" />
                <span>No understanding of what your specific audience watches</span>
              </div>
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-rose-500 dark:text-rose-400" />
                <span>Never learns from what actually worked or flopped</span>
              </div>
            </div>
          </div>

          {/* CreatorOS Box */}
          <div className="rounded-3xl border border-cyan-500/40 bg-gradient-to-br from-cyan-50/80 via-white to-indigo-50/50 dark:from-cyan-950/30 dark:to-slate-900/80 p-6 space-y-4 shadow-xl">
            <span className="rounded-md bg-cyan-500/20 px-2.5 py-1 text-xs font-bold text-cyan-800 dark:text-cyan-300">
              CreatorOS Closed-Loop Operating System
            </span>
            <div className="space-y-3 pt-2 text-xs text-slate-700 dark:text-slate-200">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <span>Learns your proven style from past transcripts and notes</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <span>Surfaces high-leverage opportunities before you ask</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <span>Audits retention drop-offs before you record</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                <span>Feeds performance signals back into your strategy loop</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 7: Who It's For */}
      <section className="mx-auto max-w-6xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <h2 className="text-center text-2xl font-bold text-slate-900 dark:text-white md:text-4xl">
          Engineered for High-Velocity Creators
        </h2>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/60 p-6 shadow-sm">
            <h3 className="font-bold text-slate-900 dark:text-white text-base">The 100k+ Creator</h3>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Stop wasting 4 hours a day researching ideas and rewriting bland AI drafts. Keep your brand voice pure and scale multi-platform output effortlessly.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/60 p-6 shadow-sm">
            <h3 className="font-bold text-slate-900 dark:text-white text-base">The Technical Founder</h3>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Run models locally on Ollama at ₹0 cost with zero proprietary data sharing. Turn complex product updates into viral technical teardowns.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/60 p-6 shadow-sm">
            <h3 className="font-bold text-slate-900 dark:text-white text-base">The Serious Media Operator</h3>
            <p className="mt-2 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              An institutional intelligence layer that persists across team members, ghostwriters, and channel expansions without diluting quality.
            </p>
          </div>
        </div>
      </section>

      {/* Section 8: FAQ */}
      <section id="faq" className="mx-auto max-w-4xl px-6 py-20 border-t border-slate-200/80 dark:border-white/10">
        <h2 className="text-center text-2xl font-bold text-slate-900 dark:text-white md:text-4xl">
          Frequently Asked Questions
        </h2>

        <div className="mt-10 space-y-3">
          {faqs.map((faq, idx) => (
            <div
              key={idx}
              className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/60 shadow-sm transition overflow-hidden"
            >
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                className="flex w-full items-center justify-between p-5 text-left text-sm font-semibold text-slate-900 dark:text-white"
              >
                <span>{faq.q}</span>
                <ChevronDown
                  className={`h-4 w-4 text-slate-500 dark:text-slate-400 transition-transform ${
                    openFaq === idx ? "rotate-180 text-cyan-600 dark:text-cyan-400" : ""
                  }`}
                />
              </button>
              {openFaq === idx && (
                <div className="px-5 pb-5 text-xs leading-relaxed text-slate-600 dark:text-slate-300 border-t border-slate-200/80 dark:border-white/5 pt-3">
                  {faq.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="mx-auto max-w-6xl px-6 py-20">
        <div className="rounded-3xl border border-slate-200/80 dark:border-white/15 bg-gradient-to-tr from-cyan-100/50 via-indigo-50/40 to-white dark:from-cyan-950/40 dark:via-indigo-950/30 dark:to-slate-900/80 p-8 text-center shadow-2xl backdrop-blur-xl md:p-14">
          <h2 className="text-balance text-3xl font-extrabold text-slate-900 dark:text-white md:text-5xl">
            Stop generating prompts. <br />
            <span className="text-cyan-700 dark:text-cyan-300">Start operating your content engine.</span>
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-sm text-slate-600 dark:text-slate-300">
            Join forward-thinking creators using CreatorOS to discover opportunities, write scripts in their voice, and compound content leverage.
          </p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href="/auth/signup"
              className="rounded-2xl bg-slate-900 text-white shadow-xl hover:bg-slate-800 dark:bg-white dark:text-slate-950 dark:hover:bg-slate-200 px-8 py-4 text-sm font-bold transition"
            >
              Start Creating Free
            </Link>
            <Link
              href="/dashboard/demo"
              className="rounded-2xl border border-slate-300 bg-white/80 text-slate-800 shadow-sm hover:bg-slate-100 dark:border-white/20 dark:bg-white/5 dark:text-white dark:hover:bg-white/10 dark:shadow-none px-8 py-4 text-sm font-semibold transition"
            >
              Explore 5-Minute VC Demo
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 dark:border-white/10 py-8 text-center text-xs text-slate-500">
        <div className="mx-auto max-w-6xl px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-3 font-medium text-slate-600 dark:text-slate-400">
            <Logo asLink href="/" height={32} />
            <span className="hidden sm:inline">&middot;</span>
            <span className="hidden sm:inline">AI-Native Creator Operating System &copy; {new Date().getFullYear()}</span>
          </div>
          <div className="flex items-center gap-4 text-slate-600 dark:text-slate-400">
            <ThemeToggle />
            <Link href="/dashboard/demo" className="hover:text-slate-950 dark:hover:text-white">VC Demo Mode</Link>
            <Link href="/auth/signup" className="hover:text-slate-950 dark:hover:text-white">Free Sign Up</Link>
            <Link href="/auth/login" className="hover:text-slate-950 dark:hover:text-white">Sign In</Link>
          </div>
        </div>
      </footer>
    </main>
  );
}
