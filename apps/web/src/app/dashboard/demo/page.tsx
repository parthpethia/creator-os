"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  ArrowRight,
  ArrowLeft,
  CheckCircle2,
  XCircle,
  Play,
  RotateCcw,
  Zap,
  Layers,
  Brain,
  TrendingUp,
  Share2,
  Clock,
  ShieldCheck,
  Award,
} from "lucide-react";

import { TeleprompterModal } from "../../../components/script-studio/teleprompter-modal";
import { RepurposeModal } from "../../../components/script-studio/repurpose-modal";
import type { GeneratedScriptOut } from "../../../lib/api/types";

type DemoStep = {
  timestamp: string;
  title: string;
  category: string;
  tagline: string;
};

const DEMO_STEPS: DemoStep[] = [
  { timestamp: "0:00", title: "Problem", category: "Positioning", tagline: "AI can generate content. It doesn't know what YOU should create." },
  { timestamp: "0:30", title: "Creator DNA", category: "Intelligence", tagline: "CreatorOS maps your authentic voice, rules, and audience resonance." },
  { timestamp: "1:15", title: "Opportunity", category: "Discovery", tagline: "Why Now, Why You, and Explainable 94/100 Opportunity Scoring." },
  { timestamp: "2:00", title: "Generate", category: "Creation", tagline: "Generate A/B/C variants scored by DNA fidelity and hook retention." },
  { timestamp: "2:45", title: "AI Reviewer", category: "Audit", tagline: "Actionable 1-click fix: Hook jumps from 72% to 91% instantly." },
  { timestamp: "3:30", title: "Studio & Prompter", category: "Execution", tagline: "Fullscreen teleprompter with auto-scroll and recording time estimate." },
  { timestamp: "4:00", title: "Repurpose", category: "Multiplication", tagline: "Turn 1 YouTube script into Reel, X Thread, LinkedIn post & Carousel." },
  { timestamp: "4:30", title: "Performance", category: "Feedback Loop", tagline: "What worked, what CreatorOS learned, and how it improves next decisions." },
  { timestamp: "5:00", title: "Close", category: "Flywheel", tagline: "The Compounding Moat: Understand → Discover → Create → Measure → Learn." },
];

export default function VcDemoPage() {
  const [currentStepIndex, setCurrentStepIndex] = useState(0);
  const [selectedVariant, setSelectedVariant] = useState<"A" | "B" | "C">("B");
  const [isReviewFixed, setIsReviewFixed] = useState(false);
  const [isPrompterOpen, setIsPrompterOpen] = useState(false);
  const [isRepurposeOpen, setIsRepurposeOpen] = useState(false);

  const activeStep = DEMO_STEPS[currentStepIndex];

  // Demo synthetic script for Alex Sharma
  const demoScript: GeneratedScriptOut = {
    id: "demo-script-alex-001",
    user_id: "00000000-0000-0000-0000-000000000001",
    idea_id: "demo-idea-alex-001",
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    selected_format: "short-form",
    title: "Why most developers are using AI coding assistants incorrectly",
    hook: isReviewFixed
      ? "The biggest mistake engineers make with Cursor isn't the prompt — it's the context window."
      : "In this video I want to discuss how developers should use AI tools properly.",
    body: (
      "When you paste a 500-line file into an LLM context, you dilute attention across boilerplate instead of logic.\n\n" +
      "Here is the 3-step rule senior devs use:\n" +
      "1. Pin interface signatures only, never full implementations.\n" +
      "2. State expected return types and edge cases before asking for code.\n" +
      "3. Prompt for the unit test FIRST — then write code to pass it.\n\n" +
      "This cuts hallucinations by 70% and gets production-ready code on your first attempt."
    ),
    cta: "Save this video for your next coding sprint and try the test-first prompt today.",
    structure_json: {
      sections: ["Hook", "Context dilution dilemma", "3-Step senior rule", "Payoff & CTA"],
      b_roll: ["Split screen with Cursor IDE", "Context window token visual"],
    },
    creator_notes: [
      "Keep pacing sharp (0-3s opening).",
      "Tone is direct, conversational, and relentlessly practical.",
    ],
    voice_match_score: selectedVariant === "A" ? 96 : selectedVariant === "B" ? 81 : 78,
    tone_match_score: 92,
    hook_match_score: isReviewFixed ? 91 : selectedVariant === "A" ? 82 : selectedVariant === "B" ? 94 : 97,
    strategic_alignment_score: 95,
    export_payload: { format: "short-form", version: "demo-v2" },
    generation_status: "ready",
    voice_confidence_used: 94,
    prior_script_count: 25,
    retrieved_chunk_count: 8,
    dominant_tone_used: "Direct, conversational, and relentlessly practical",
    top_patterns_used: ["3-step rule framework", "contrarian hook opening"],
    voice_context_enabled: true,
    retrieval_strength: "high",
    voice_disabled_reason: "",
    audience_sophistication: "advanced",
    audience_resonance_themes: ["developer productivity", "AI context dilution"],
    audience_cta_recommendation: "Direct save/bookmark CTA with prompt action",
    audience_confidence: 91,
    is_published: true,
    published_at: new Date().toISOString(),
    performance_confidence: 93,
    best_performing_pattern_used: "3-step rule framework",
  };

  const handleNext = () => {
    if (currentStepIndex < DEMO_STEPS.length - 1) {
      setCurrentStepIndex((prev) => prev + 1);
    }
  };

  const handlePrev = () => {
    if (currentStepIndex > 0) {
      setCurrentStepIndex((prev) => prev - 1);
    }
  };

  return (
    <div className="space-y-6">
      {/* MANDATORY SYNTHETIC DATA BANNER */}
      <div className="flex items-center justify-between rounded-2xl border border-amber-500/40 bg-amber-500/10 px-5 py-3 text-xs text-amber-200">
        <div className="flex items-center gap-2">
          <span className="flex h-2.5 w-2.5 rounded-full bg-amber-400 animate-pulse" />
          <strong className="font-bold tracking-wider uppercase">DEMO / SYNTHETIC DATA:</strong>
          <span>Alex Sharma &middot; AI + Developer Productivity (25 scripts, 14 published videos, YouTube)</span>
        </div>
        <span className="hidden sm:inline-block rounded-md bg-amber-500/20 px-2 py-0.5 text-[10px] font-bold uppercase">
          Sample workspace
        </span>
      </div>

      {/* 5-MINUTE TIMELINE SCRUBBER */}
      <section className="rounded-3xl border border-white/10 bg-slate-900/80 p-5 shadow-xl backdrop-blur-md">
        <div className="flex items-center justify-between pb-3 border-b border-white/10">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-400">
              Sample creator walkthrough
            </span>
            <h2 className="text-sm font-bold text-white">
              Step {currentStepIndex + 1} of {DEMO_STEPS.length}: {activeStep.title} ({activeStep.timestamp})
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handlePrev}
              disabled={currentStepIndex === 0}
              className="flex items-center gap-1 rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-white/10 disabled:opacity-30"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back</span>
            </button>
            <button
              type="button"
              onClick={handleNext}
              disabled={currentStepIndex === DEMO_STEPS.length - 1}
              className="flex items-center gap-1 rounded-xl bg-cyan-400 px-4 py-1.5 text-xs font-bold text-slate-950 hover:bg-cyan-300 disabled:opacity-30"
            >
              <span>Next</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Timeline Pills */}
        <div className="mt-4 flex flex-wrap gap-1.5">
          {DEMO_STEPS.map((step, idx) => (
            <button
              key={step.timestamp}
              type="button"
              onClick={() => setCurrentStepIndex(idx)}
              className={`rounded-xl px-2.5 py-1 text-[11px] font-semibold transition ${
                currentStepIndex === idx
                  ? "bg-white text-slate-950 shadow"
                  : idx < currentStepIndex
                  ? "border border-emerald-400/30 bg-emerald-500/10 text-emerald-300"
                  : "border border-white/10 bg-slate-950 text-slate-400 hover:bg-slate-800"
              }`}
            >
              {step.timestamp} {step.title}
            </button>
          ))}
        </div>
      </section>

      {/* STEP CONTENT CONTAINER */}
      <div className="rounded-3xl border border-white/15 bg-slate-900/90 p-6 md:p-8 shadow-2xl backdrop-blur-xl min-h-[460px]">
        {/* 0:00 - THE PROBLEM */}
        {currentStepIndex === 0 && (
          <div className="space-y-6 max-w-3xl animate-fadeIn">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3.5 py-1 text-xs font-medium text-cyan-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>0:00 &mdash; The Core Problem</span>
            </div>
            <h2 className="text-3xl font-extrabold text-white md:text-5xl leading-tight">
              &ldquo;AI can generate content. <br />
              <span className="text-cyan-400">It doesn&apos;t know what YOU should create.&rdquo;</span>
            </h2>
            <div className="space-y-3 text-sm leading-relaxed text-slate-300">
              <p>
                Every existing AI script tool operates as a one-way prompt wrapper. You type an idea, get generic internet consensus text, and copy-paste it into an editor.
              </p>
              <p>
                The tool has <strong>zero memory</strong> of your voice, <strong>no understanding</strong> of what your audience actually clicks or watches, and <strong>never learns</strong> from what performed.
              </p>
              <p className="text-white font-semibold">
                CreatorOS solves this with a closed-loop content operating system that learns how you create, discovers your highest-leverage opportunities, helps you make them, and learns from performance.
              </p>
            </div>
            <div className="pt-4">
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-2xl bg-cyan-400 px-6 py-3 text-xs font-bold text-slate-950 hover:bg-cyan-300 shadow"
              >
                <span>Step 2: Inspect Creator DNA (0:30)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 0:30 - CREATOR DNA */}
        {currentStepIndex === 1 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  0:30 &mdash; The Intellectual Asset
                </span>
                <h3 className="text-2xl font-bold text-white">Creator DNA: Alex Sharma</h3>
              </div>
              <div className="rounded-xl border border-emerald-400/30 bg-emerald-400/10 px-3 py-1.5 text-right">
                <p className="text-[10px] uppercase text-emerald-300">Confidence</p>
                <p className="text-lg font-black text-emerald-200">87%</p>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2 text-xs">
              <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 space-y-2">
                <p className="font-bold text-cyan-300 uppercase tracking-wider text-[10px]">VOICE &amp; PACING</p>
                <p className="text-white font-medium">Direct, Conversational, Relentlessly Practical</p>
                <p className="text-slate-400">Pacing: Fast 0-3s hook, dense tactical middle, no fluff.</p>
              </div>

              <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 space-y-2">
                <p className="font-bold text-indigo-300 uppercase tracking-wider text-[10px]">HOOK DNA</p>
                <p className="text-white font-medium">Questions, Contrarian observations, Curiosity gaps</p>
                <p className="text-slate-400">Example: &ldquo;Why most creators do X backwards...&rdquo;</p>
              </div>

              <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 space-y-2">
                <p className="font-bold text-emerald-300 uppercase tracking-wider text-[10px]">CONTENT PILLARS</p>
                <p className="text-white font-medium">AI Coding Tools &middot; Dev Productivity &middot; Architecture</p>
              </div>

              <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 space-y-2">
                <p className="font-bold text-purple-300 uppercase tracking-wider text-[10px]">BRAND RULES</p>
                <div className="space-y-1 text-slate-300">
                  <div className="flex items-center gap-1.5 text-emerald-300">
                    <CheckCircle2 className="h-3 w-3" />
                    <span>Always show real code within 15s</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-rose-300">
                    <XCircle className="h-3 w-3" />
                    <span>Never open with &ldquo;Hey guys&rdquo;</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-white/10 text-xs">
              <span className="text-slate-400">Based on: 27 scripts &middot; 14 published videos &middot; 8 performance signals</span>
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-4 py-2 font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 3: Discover Opportunity (1:15)</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* 1:15 - OPPORTUNITY INTELLIGENCE */}
        {currentStepIndex === 2 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  1:15 &mdash; Opportunity Discovery
                </span>
                <h3 className="text-2xl font-bold text-white">Why Now, Why You, Opportunity 94/100</h3>
              </div>
              <span className="rounded-full bg-emerald-400/20 text-emerald-300 border border-emerald-400/30 px-3 py-1 text-xs font-bold">
                High Opportunity
              </span>
            </div>

            <div className="rounded-2xl border border-white/10 bg-slate-950 p-6 space-y-4">
              <h4 className="text-lg font-bold text-white">
                &ldquo;Why most developers are using AI coding assistants incorrectly&rdquo;
              </h4>

              <div className="space-y-2.5 text-xs text-slate-300">
                <div>
                  <strong className="text-cyan-300">WHY NOW: </strong>
                  AI coding tools surged 400% in adoption this quarter, but developers report diminishing code quality.
                </div>
                <div>
                  <strong className="text-indigo-300">WHY YOU: </strong>
                  Your audience historically responds 2.2x higher to contrarian developer productivity teardowns.
                </div>
                <div>
                  <strong className="text-amber-300">THE ANGLE: </strong>
                  &ldquo;The biggest mistake engineers make with Cursor isn&apos;t the prompt &mdash; it&apos;s the context window.&rdquo;
                </div>
              </div>

              <div className="grid grid-cols-4 gap-2 pt-2 text-center text-xs">
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
                  <p className="text-[10px] text-slate-400">Creator Fit</p>
                  <p className="font-bold text-emerald-300">94%</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
                  <p className="text-[10px] text-slate-400">Audience Fit</p>
                  <p className="font-bold text-cyan-300">91%</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
                  <p className="text-[10px] text-slate-400">Momentum</p>
                  <p className="font-bold text-indigo-300">88%</p>
                </div>
                <div className="rounded-xl border border-white/5 bg-slate-900/60 p-2">
                  <p className="text-[10px] text-slate-400">Originality</p>
                  <p className="font-bold text-purple-300">84%</p>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Click Create Script (2:00)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 2:00 - SCRIPT GENERATION & VARIANT COMPARISON */}
        {currentStepIndex === 3 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  2:00 &mdash; Script Generation
                </span>
                <h3 className="text-2xl font-bold text-white">Compare A/B/C Script Variants</h3>
              </div>
              <span className="text-xs text-slate-400">Scored against Alex Sharma DNA</span>
            </div>

            {/* Product-level reasoning */}
            <div className="rounded-xl border border-cyan-400/20 bg-cyan-950/20 p-3 text-xs text-cyan-200 space-y-1">
              <p className="font-bold text-cyan-300">Why this script was generated:</p>
              <div className="grid grid-cols-2 gap-1 text-[11px] text-slate-300">
                <p>✓ Matches your conversational, analytical tone</p>
                <p>✓ Uses your proven question &amp; consequence hook pattern</p>
                <p>✓ Targets your highest-performing AI Tools pillar</p>
                <p>✓ Incorporates strict rule: Real code in first 15s</p>
              </div>
            </div>

            {/* 3 Interactive Variant Cards */}
            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              <button
                type="button"
                onClick={() => setSelectedVariant("A")}
                className={`rounded-2xl border p-4 text-left transition ${
                  selectedVariant === "A"
                    ? "border-cyan-400 bg-cyan-950/40 ring-1 ring-cyan-400"
                    : "border-white/10 bg-slate-950/70 hover:bg-slate-950"
                }`}
              >
                <p className="font-bold text-white">A &mdash; Your Voice</p>
                <p className="text-[11px] text-slate-400 mt-1">High fidelity to current historical baseline.</p>
                <div className="mt-3 flex justify-between text-[11px]">
                  <span>DNA Fidelity: <strong className="text-emerald-300">96%</strong></span>
                  <span>Hook: <strong className="text-cyan-300">82%</strong></span>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setSelectedVariant("B")}
                className={`rounded-2xl border p-4 text-left transition relative ${
                  selectedVariant === "B"
                    ? "border-cyan-400 bg-cyan-950/40 ring-2 ring-cyan-400"
                    : "border-white/10 bg-slate-950/70 hover:bg-slate-950"
                }`}
              >
                <span className="absolute right-3 top-3 rounded-full bg-cyan-400 px-2 py-0.5 text-[9px] font-extrabold text-slate-950">
                  Recommended
                </span>
                <p className="font-bold text-cyan-300">B &mdash; High Curiosity</p>
                <p className="text-[11px] text-slate-400 mt-1">Optimal balance between voice and audience retention.</p>
                <div className="mt-3 flex justify-between text-[11px]">
                  <span>DNA Fidelity: <strong className="text-emerald-300">81%</strong></span>
                  <span>Hook: <strong className="text-cyan-300">94%</strong></span>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setSelectedVariant("C")}
                className={`rounded-2xl border p-4 text-left transition ${
                  selectedVariant === "C"
                    ? "border-cyan-400 bg-cyan-950/40 ring-1 ring-cyan-400"
                    : "border-white/10 bg-slate-950/70 hover:bg-slate-950"
                }`}
              >
                <p className="font-bold text-white">C &mdash; Contrarian</p>
                <p className="text-[11px] text-slate-400 mt-1">Aggressive hook targeting maximum initial watch time.</p>
                <div className="mt-3 flex justify-between text-[11px]">
                  <span>DNA Fidelity: <strong className="text-emerald-300">78%</strong></span>
                  <span>Hook: <strong className="text-cyan-300">97%</strong></span>
                </div>
              </button>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-white/10 text-xs">
              <span className="text-slate-400">
                Selected: <strong>Variant {selectedVariant}</strong> (Reasoning: strongest retention balance)
              </span>
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-4 py-2 font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 5: Audit Hook (2:45)</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* 2:45 - ACTIONABLE AI REVIEWER (HERO DEMO MOMENT: 72 -> 91 FIX) */}
        {currentStepIndex === 4 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  2:45 &mdash; Actionable AI Reviewer
                </span>
                <h3 className="text-2xl font-bold text-white">Fix Friction Before Recording</h3>
              </div>
              <span
                className={`rounded-full px-3 py-1 text-xs font-extrabold transition-all border ${
                  isReviewFixed
                    ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-300"
                    : "border-amber-400/40 bg-amber-500/15 text-amber-300"
                }`}
              >
                Hook Score: {isReviewFixed ? "91% ↑ Fixed" : "72%"}
              </span>
            </div>

            {/* Hook Text Display */}
            <div className="rounded-2xl border border-white/10 bg-slate-950 p-5 space-y-2 text-xs">
              <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">
                Active Opening Line:
              </span>
              <p className="text-sm font-semibold text-white leading-relaxed">
                {isReviewFixed ? (
                  <span className="text-emerald-300 font-bold">
                    &ldquo;The biggest mistake engineers make with Cursor isn&apos;t the prompt &mdash; it&apos;s the context window.&rdquo;
                  </span>
                ) : (
                  <span className="text-amber-200">
                    &ldquo;In this video I want to discuss how developers should use AI tools properly.&rdquo;
                  </span>
                )}
              </p>
            </div>

            {/* Audit Diagnostic & 1-Click Fix */}
            <div className="rounded-2xl border border-white/10 bg-slate-950/80 p-5 space-y-3 text-xs">
              <div>
                <span className="font-bold text-amber-400 uppercase tracking-wider text-[10px]">Problem: </span>
                <span className="text-slate-300">
                  {isReviewFixed
                    ? "Resolved. Opening hook now introduces high stakes in the first 2 seconds."
                    : "The first sentence explains the topic before creating curiosity or high stakes."}
                </span>
              </div>

              <div>
                <span className="font-bold text-cyan-400 uppercase tracking-wider text-[10px]">Suggestion: </span>
                <span className="text-slate-300">
                  Open with an immediate consequence to eliminate 0-3s drop-off risk.
                </span>
              </div>

              <div className="pt-2">
                <button
                  type="button"
                  onClick={() => setIsReviewFixed((prev) => !prev)}
                  className={`w-full rounded-2xl py-3 text-xs font-extrabold transition shadow-lg ${
                    isReviewFixed
                      ? "bg-slate-800 text-slate-300 hover:bg-slate-700"
                      : "bg-cyan-400 text-slate-950 hover:bg-cyan-300"
                  }`}
                >
                  {isReviewFixed ? "Revert Fix (Show 72%)" : "Apply Fix (Watch Score Jump to 91% ↑)"}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 6: Studio &amp; Teleprompter (3:30)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 3:30 - STUDIO & TELEPROMPTER */}
        {currentStepIndex === 5 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  3:30 &mdash; Studio &amp; Production Teleprompter
                </span>
                <h3 className="text-2xl font-bold text-white">Record with Real Pacing</h3>
              </div>
              <div className="flex items-center gap-2 text-xs text-cyan-300">
                <Clock className="h-4 w-4" />
                <span>Est. Time: 1m 24s (128 words @ 140 WPM)</span>
              </div>
            </div>

            <div className="rounded-2xl border border-white/10 bg-slate-950 p-5 space-y-3 text-xs">
              <p className="font-bold text-white text-sm">{demoScript.title}</p>
              <div className="space-y-2 text-slate-300">
                <p className="font-semibold text-emerald-300">[Hook]: {demoScript.hook}</p>
                <p className="whitespace-pre-line">[Body]: {demoScript.body}</p>
                <p className="font-semibold text-cyan-300">[CTA]: {demoScript.cta}</p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2">
              <button
                type="button"
                onClick={() => setIsPrompterOpen(true)}
                className="flex items-center gap-2 rounded-xl bg-emerald-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-emerald-300 shadow"
              >
                <Play className="h-3.5 w-3.5" />
                <span>Launch Fullscreen Teleprompter</span>
              </button>

              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 7: Repurpose Script (4:00)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 4:00 - REPURPOSING */}
        {currentStepIndex === 6 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  4:00 &mdash; High-Impact Multi-Platform Repurposing
                </span>
                <h3 className="text-2xl font-bold text-white">1 Script &rarr; 6 Channel Derivatives</h3>
              </div>
              <span className="text-xs text-slate-400">Generated strictly from Creator DNA</span>
            </div>

            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">Instagram Reel / TikTok</p>
                <p className="text-slate-400">30-45s vertical video cutdown with visual hook overlay.</p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">X (Twitter) Thread</p>
                <p className="text-slate-400">5-tweet numbered playbook optimized for retweets.</p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">LinkedIn Thought Leadership</p>
                <p className="text-slate-400">Professional framing driving &lsquo;see more&rsquo; clicks.</p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">Carousel Slides (PDF)</p>
                <p className="text-slate-400">5 visual slides formatted with high-contrast text.</p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">YouTube Shorts Script</p>
                <p className="text-slate-400">60-second pacing in vertical video safe zones.</p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
                <p className="font-bold text-white">Caption &amp; Hashtags</p>
                <p className="text-slate-400">Algorithmic discovery prompt stimulating comments.</p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2">
              <button
                type="button"
                onClick={() => setIsRepurposeOpen(true)}
                className="flex items-center gap-2 rounded-xl bg-indigo-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-indigo-300 shadow"
              >
                <Share2 className="h-3.5 w-3.5" />
                <span>Open Repurposing Studio Modal</span>
              </button>

              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 8: Performance Learning (4:30)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 4:30 - PERFORMANCE & LEARNING */}
        {currentStepIndex === 7 && (
          <div className="space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div>
                <span className="text-xs font-bold uppercase tracking-[0.16em] text-cyan-400">
                  4:30 &mdash; Continuous Performance Learning
                </span>
                <h3 className="text-2xl font-bold text-white">The Intelligence Loop in Action</h3>
              </div>
              <span className="rounded-full border border-emerald-400/30 bg-emerald-500/10 px-3 py-1 text-xs font-bold text-emerald-300">
                184.5k Views Analyzed
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-2 text-xs">
              <div className="rounded-2xl border border-white/10 bg-slate-950 p-5 space-y-2">
                <p className="font-bold text-emerald-400 uppercase tracking-wider text-[10px]">WHAT WORKED</p>
                <p className="font-semibold text-white text-sm">Question &amp; Consequence Hooks</p>
                <p className="text-slate-300">
                  7 of top 10 videos open with this format, generating +31% higher average retention.
                </p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-slate-950 p-5 space-y-2">
                <p className="font-bold text-cyan-400 uppercase tracking-wider text-[10px]">WHAT CREATOROS LEARNED</p>
                <p className="font-semibold text-white text-sm">Numbered Tactical Frameworks</p>
                <p className="text-slate-300">
                  3-step scripts drive 1.8x higher bookmark rate than high-level motivational advice.
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-cyan-400/30 bg-cyan-950/20 p-4 text-xs text-cyan-200">
              <strong>Recommendation for next script: </strong>
              Prioritize question hooks for the AI Tools pillar. CreatorOS applies this automatically.
            </div>

            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={handleNext}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2.5 text-xs font-bold text-slate-950 hover:bg-cyan-300"
              >
                <span>Step 9: Pitch Close (5:00)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* 5:00 - CLOSE & FLYWHEEL */}
        {currentStepIndex === 8 && (
          <div className="space-y-6 animate-fadeIn max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3.5 py-1 text-xs font-medium text-cyan-300">
              <Award className="h-3.5 w-3.5" />
              <span>5:00 &mdash; Pitch Close</span>
            </div>

            <h2 className="text-3xl font-extrabold text-white md:text-5xl leading-tight">
              The Moat: <br />
              <span className="text-cyan-400">Compounding Creator Intelligence.</span>
            </h2>

            <p className="text-sm text-slate-300 leading-relaxed">
              Every video published through CreatorOS makes the next video more authentic, more strategic, and higher-performing.
            </p>

            <div className="rounded-2xl border border-white/10 bg-slate-950 p-5 text-xs font-bold text-white flex flex-wrap items-center justify-between gap-2">
              <span>UNDERSTAND</span>
              <span>&rarr;</span>
              <span>DISCOVER</span>
              <span>&rarr;</span>
              <span>CREATE</span>
              <span>&rarr;</span>
              <span>REVIEW</span>
              <span>&rarr;</span>
              <span>MEASURE</span>
              <span>&rarr;</span>
              <span className="text-cyan-400">LEARN</span>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-4">
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-2 rounded-2xl bg-white px-6 py-3 text-xs font-bold text-slate-950 shadow hover:bg-slate-200"
              >
                <span>Enter Live Creator Workspace</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
              <button
                type="button"
                onClick={() => setCurrentStepIndex(0)}
                className="inline-flex items-center gap-1.5 rounded-2xl border border-white/20 bg-white/5 px-4 py-3 text-xs font-semibold text-slate-300 hover:bg-white/10"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Restart sample walkthrough</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Embedded Modals */}
      {isPrompterOpen && (
        <TeleprompterModal
          isOpen={isPrompterOpen}
          onClose={() => setIsPrompterOpen(false)}
          title={demoScript.title}
          hook={demoScript.hook}
          body={demoScript.body}
          cta={demoScript.cta}
        />
      )}

      {isRepurposeOpen && (
        <RepurposeModal
          isOpen={isRepurposeOpen}
          onClose={() => setIsRepurposeOpen(false)}
          script={demoScript}
          creatorTone="Direct, conversational, and relentlessly practical"
        />
      )}
    </div>
  );
}
