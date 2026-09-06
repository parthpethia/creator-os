"use client";

import { useState } from "react";
import { Sparkles, ArrowRight, Brain, Lightbulb, CheckCircle2 } from "lucide-react";
import type { IdeaFormat, IdeaGoal } from "./idea-types";

type CustomIdeaModalProps = {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: {
    topic: string;
    goal: IdeaGoal;
    format: IdeaFormat;
  }) => Promise<void>;
  isSubmitting?: boolean;
};

export function CustomIdeaModal({
  isOpen,
  onClose,
  onSubmit,
  isSubmitting = false,
}: CustomIdeaModalProps) {
  const [topic, setTopic] = useState("");
  const [goal, setGoal] = useState<IdeaGoal>("Growth");
  const [format, setFormat] = useState<IdeaFormat>("Short-form");
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) {
      setError("Please share what you want to talk about.");
      return;
    }
    setError(null);
    try {
      await onSubmit({ topic: topic.trim(), goal, format });
      setTopic("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to enrich topic");
    }
  };

  // Preview interpretation of the idea through Creator DNA
  const hasInput = topic.trim().length > 10;
  const simulatedScore = Math.min(96, Math.max(82, 80 + (topic.length % 15)));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm animate-fadeIn">
      <div className="w-full max-w-xl rounded-3xl border border-white/15 bg-slate-900 p-6 md:p-8 shadow-2xl space-y-5">
        <div className="flex items-center justify-between border-b border-white/10 pb-3">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-cyan-400/20 text-cyan-300">
              <Sparkles className="h-4 w-4" />
            </div>
            <h3 className="text-base font-bold text-white">Custom Idea Intelligence</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white transition text-sm"
          >
            ✕
          </button>
        </div>

        <p className="text-xs leading-relaxed text-slate-300">
          Enter any raw concept or thought. CreatorOS runs it through your Creator DNA to find your audience angle, contrarian hooks, and recommended structure.
        </p>

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 mb-1.5">
              What do you want to talk about?
            </label>
            <textarea
              rows={3}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. I want to talk about how I got my first software engineering internship without a CS degree..."
              className="w-full rounded-2xl border border-white/10 bg-slate-950 p-3.5 text-xs text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 mb-1.5">
                Target Format
              </label>
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value as IdeaFormat)}
                className="w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value="Short-form">Short-form (60s)</option>
                <option value="Long-form">Long-form (YouTube)</option>
                <option value="Carousel">Carousel</option>
                <option value="Thread">X / Twitter Thread</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 mb-1.5">
                Strategic Goal
              </label>
              <select
                value={goal}
                onChange={(e) => setGoal(e.target.value as IdeaGoal)}
                className="w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value="Growth">Growth</option>
                <option value="Authority">Authority</option>
                <option value="Engagement">Engagement</option>
              </select>
            </div>
          </div>

          {/* DNA Interpretation Preview Pipeline */}
          {hasInput && (
            <div className="rounded-2xl border border-cyan-400/30 bg-slate-950/80 p-4 text-xs space-y-3 animate-fadeIn">
              <div className="flex items-center justify-between border-b border-white/10 pb-2">
                <span className="font-bold text-cyan-300 flex items-center gap-1.5">
                  <Brain className="h-3.5 w-3.5" />
                  <span>Creator DNA Interpretation</span>
                </span>
                <span className="rounded-full bg-emerald-400/20 text-emerald-300 px-2 py-0.5 font-bold text-[10px]">
                  Opportunity Score: {simulatedScore}/100
                </span>
              </div>

              <div className="space-y-2 text-slate-300">
                <div>
                  <span className="font-semibold text-slate-200">Audience Angle: </span>
                  <span>Direct tactical implementation emphasizing portfolio leverage over traditional credentials.</span>
                </div>
                <div>
                  <span className="font-semibold text-slate-200">Recommended Hook: </span>
                  <span className="text-cyan-200 italic">
                    &ldquo;{topic.trim().split(".")[0] || topic.trim()} &mdash; here are the 3 non-obvious rules I used.&rdquo;
                  </span>
                </div>
              </div>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-white/10 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-white/5"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-5 py-2 text-xs font-bold text-slate-950 shadow transition hover:bg-cyan-300 disabled:opacity-50"
            >
              <span>{isSubmitting ? "Enriching via DNA..." : "Generate Script"}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
