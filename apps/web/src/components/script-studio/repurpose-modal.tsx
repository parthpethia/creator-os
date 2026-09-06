"use client";

import React, { useState } from "react";
import {
  Sparkles,
  Copy,
  Check,
  X,
  Share2,
  Layers,
  FileText,
} from "lucide-react";
import type { GeneratedScriptOut } from "../../lib/api/types";

type RepurposeModalProps = {
  isOpen: boolean;
  onClose: () => void;
  script: GeneratedScriptOut;
  creatorTone?: string;
};

type RepurposedItem = {
  key: string;
  label: string;
  icon: string;
  headline: string;
  content: string;
  tips: string[];
};

export function RepurposeModal({
  isOpen,
  onClose,
  script,
  creatorTone = "Direct, conversational, and analytical",
}: RepurposeModalProps) {
  const [activeTab, setActiveTab] = useState<string>("instagram_reel");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  if (!isOpen) return null;

  const title = script.title || "Content Script";
  const hook = script.hook || "Opening hook statement.";
  const body = script.body || "Main narrative breakdown.";
  const cta = script.cta || "Follow for more strategies.";

  // Generate multi-platform derivatives adhering to Creator DNA
  const derivatives: RepurposedItem[] = [
    {
      key: "instagram_reel",
      label: "Instagram Reel / TikTok",
      icon: "Instagram",
      headline: `Reel Concept: ${title}`,
      content: `[VISUAL HOOK: Quick cut to camera or bold text overlay]\n"${hook}"\n\n[BODY - 30-45s PACING]:\n${body}\n\n[CALL TO ACTION]:\n"${cta}"`,
      tips: [
        "First 3 seconds visually jarring with high-contrast text overlay",
        `Tone matches your signature: ${creatorTone}`,
        "Add dynamic auto-captions for 85% sound-off mobile viewers",
      ],
    },
    {
      key: "x_thread",
      label: "X (Twitter) Thread",
      icon: "Twitter",
      headline: `X Thread: ${title}`,
      content: `1/ ${hook} 🧵\n\nA quick breakdown of why this matters for creators:\n\n---\n\n2/ When you execute without a system, you dilute your leverage across low-value tasks.\n\nHere is the 3-step rule to fix it:\n\n---\n\n3/ Step 1: Pin interfaces and core constraints first, never boilerplate.\n\n---\n\n4/ Step 2: Test the expected output against real failure scenarios.\n\n---\n\n5/ TL;DR:\n${cta}\n\nIf you found this valuable, retweet the first post to share the knowledge!`,
      tips: [
        "Uses your proven curiosity-driven hook opener",
        "Short punchy paragraphs maximize viral read-through rate",
      ],
    },
    {
      key: "linkedin_post",
      label: "LinkedIn Thought Leadership",
      icon: "Linkedin",
      headline: `LinkedIn: ${title}`,
      content: `${hook}\n\nHere is what most teams get wrong:\n\n${body}\n\nKey Strategic Takeaway:\nConsistency and systems beat random bursts of inspiration every single time.\n\n${cta}\n\n#CreatorEconomy #Productivity #Engineering #Strategy`,
      tips: [
        "High-status professional framing without motivational fluff",
        "White-space line breaks optimize click-through on '...see more'",
      ],
    },
    {
      key: "carousel",
      label: "Carousel Slides (PDF)",
      icon: "Layers",
      headline: `Carousel: ${title}`,
      content: `Slide 1 (Cover): ${hook}\n\nSlide 2: The Core Dilemma\n${body.slice(0, 140)}...\n\nSlide 3: The 3-Step Solution Framework\nClear numbered visual breakdown.\n\nSlide 4: Real-World Case Study\nReal benchmarks and measurable outcomes.\n\nSlide 5: Summary & Next Action\n${cta}`,
      tips: [
        "Slide 1 must have high-contrast bold typography",
        "Keep each slide under 28 words for maximum swipe retention",
      ],
    },
    {
      key: "short_form",
      label: "YouTube Short (60s)",
      icon: "Youtube",
      headline: `Shorts Script: ${title}`,
      content: `[0:00 - 0:03 HOOK]: ${hook}\n\n[0:03 - 0:45 BODY]:\n${body}\n\n[0:45 - 0:55 PAYOFF & CTA]:\n${cta}`,
      tips: [
        "Target length: 130-150 words for 60 seconds",
        "Keep key titles in the vertical video safe zone",
      ],
    },
    {
      key: "caption",
      label: "Caption & Hashtags",
      icon: "FileText",
      headline: `Caption: ${title}`,
      content: `${hook}\n\n${body.slice(0, 240)}...\n\nDrop a comment below if you've run into this!\n\n${cta}\n\n#contentcreator #strategy #growth #creatoros #productivity`,
      tips: [
        "First 120 characters contain the primary hook",
        "Engaging question prompt stimulates comment algorithms",
      ],
    },
  ];

  const currentItem = derivatives.find((d) => d.key === activeTab) || derivatives[0];

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm animate-fadeIn">
      <div className="flex h-[90vh] max-h-[780px] w-full max-w-4xl flex-col rounded-3xl border border-white/15 bg-slate-900 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/10 bg-slate-950/60 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-tr from-cyan-400 to-indigo-500 text-slate-950">
              <Share2 className="h-4 w-4" />
            </div>
            <div>
              <span className="text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-300">
                Multi-Platform Repurposing Engine
              </span>
              <h3 className="text-base font-bold text-white">
                Repurpose Across All Channels
              </h3>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Format Selector Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-white/10 bg-slate-950/40 px-6 py-3">
          {derivatives.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setActiveTab(item.key)}
              className={`flex items-center gap-2 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                activeTab === item.key
                  ? "bg-cyan-400 text-slate-950 shadow"
                  : "border border-white/10 bg-slate-900/60 text-slate-300 hover:bg-slate-800"
              }`}
            >
              <span>{item.label}</span>
            </button>
          ))}
        </div>

        {/* Derivative Content & Tips Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Generated from Creator DNA
              </p>
              <h4 className="text-lg font-bold text-white mt-0.5">{currentItem.headline}</h4>
            </div>

            <button
              type="button"
              onClick={() => handleCopy(currentItem.content, currentItem.key)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-bold text-slate-950 shadow transition hover:bg-slate-200"
            >
              {copiedKey === currentItem.key ? (
                <>
                  <Check className="h-3.5 w-3.5 text-emerald-600" />
                  <span>Copied to Clipboard!</span>
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  <span>Copy Asset</span>
                </>
              )}
            </button>
          </div>

          {/* Asset Text Card */}
          <div className="rounded-2xl border border-white/10 bg-slate-950 p-5">
            <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-200">
              {currentItem.content}
            </pre>
          </div>

          {/* Strategic Distribution Tips */}
          <div className="rounded-2xl border border-cyan-400/20 bg-cyan-950/20 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold text-cyan-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Algorithmic Optimization Rules</span>
            </div>
            <ul className="space-y-1 text-xs text-slate-300">
              {currentItem.tips.map((tip, idx) => (
                <li key={idx} className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-cyan-400" />
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
