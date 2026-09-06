"use client";

import { useState } from "react";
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
      setError("Please describe the topic you want to create about.");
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm animate-fadeIn">
      <div className="w-full max-w-lg rounded-2xl border border-white/10 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-white">Add My Own Topic</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white transition"
          >
            &times;
          </button>
        </div>

        <p className="mt-1 text-xs text-slate-400">
          Enter any concept or topic. CreatorOS will strategically enrich it using your Creator DNA,
          voice patterns, and strategic strengths.
        </p>

        {error ? (
          <div className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
            {error}
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
              Topic or Angle
            </label>
            <textarea
              rows={3}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. Why most creators burn out within 6 months and the 3 systems to prevent it..."
              className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
                Strategic Goal
              </label>
              <select
                value={goal}
                onChange={(e) => setGoal(e.target.value as IdeaGoal)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value="Growth">Growth</option>
                <option value="Authority">Authority</option>
                <option value="Engagement">Engagement</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
                Format
              </label>
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value as IdeaFormat)}
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
              >
                <option value="Short-form">Short-form</option>
                <option value="Long-form">Long-form</option>
                <option value="Carousel">Carousel</option>
                <option value="Thread">Thread</option>
              </select>
            </div>
          </div>

          <div className="mt-6 flex justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/5"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-xl bg-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:opacity-50"
            >
              {isSubmitting ? "Enriching with DNA..." : "Enrich & Add Idea"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
