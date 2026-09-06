"use client";

import { useState } from "react";

type SectionAiModalProps = {
  isOpen: boolean;
  onClose: () => void;
  sectionName: string;
  currentText: string;
  onApply: (newText: string) => void;
  onRewrite: (instruction: string) => Promise<{
    rewritten_text: string;
    alternatives?: string[];
    explanation?: string;
  }>;
};

const PRESET_INSTRUCTIONS = [
  "Make punchier",
  "Make shorter & tighter",
  "Make more conversational",
  "Add curiosity gap",
  "Add storytelling contrast",
  "Add concrete statistics",
  "Give 5 alternatives",
];

export function SectionAiModal({
  isOpen,
  onClose,
  sectionName,
  currentText,
  onApply,
  onRewrite,
}: SectionAiModalProps) {
  const [instruction, setInstruction] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<{
    rewritten_text: string;
    alternatives?: string[];
    explanation?: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleRun = async (selectedInstruction?: string) => {
    const promptToRun = (selectedInstruction ?? instruction).trim();
    if (!promptToRun) {
      setError("Please specify how you want to refine this section.");
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const res = await onRewrite(promptToRun);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI rewrite failed. Please check provider health.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm animate-fadeIn">
      <div className="w-full max-w-xl rounded-2xl border border-white/10 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-white">AI Section Assistant</h3>
            <p className="text-xs text-slate-400 capitalize">Refining {sectionName} with Creator DNA context</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-white transition"
          >
            &times;
          </button>
        </div>

        {/* Current Text snippet */}
        <div className="mt-4 rounded-xl border border-white/10 bg-slate-950/60 p-3 text-xs text-slate-300">
          <p className="text-[10px] uppercase font-semibold text-slate-500 mb-1">Current {sectionName}:</p>
          <p className="italic line-clamp-3">&ldquo;{currentText}&rdquo;</p>
        </div>

        {/* Presets */}
        <div className="mt-4">
          <p className="text-[11px] text-slate-400 mb-1.5">Quick Actions:</p>
          <div className="flex flex-wrap gap-1.5">
            {PRESET_INSTRUCTIONS.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => {
                  setInstruction(preset);
                  void handleRun(preset);
                }}
                disabled={isLoading}
                className="rounded-lg border border-white/10 bg-slate-950 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200 transition disabled:opacity-50"
              >
                {preset}
              </button>
            ))}
          </div>
        </div>

        {/* Custom Input */}
        <div className="mt-4 flex gap-2">
          <input
            type="text"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                void handleRun();
              }
            }}
            placeholder="e.g. Make it sound like a confidential insider confession..."
            className="flex-1 rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
          />
          <button
            type="button"
            onClick={() => void handleRun()}
            disabled={isLoading}
            className="rounded-xl bg-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-300 transition disabled:opacity-50"
          >
            {isLoading ? "Rewriting..." : "Refine"}
          </button>
        </div>

        {error ? (
          <div className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">
            {error}
          </div>
        ) : null}

        {/* Result & Alternatives */}
        {result ? (
          <div className="mt-4 space-y-3 rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-4 animate-fadeIn">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-cyan-300 uppercase tracking-wider">AI Suggestion:</span>
              <button
                type="button"
                onClick={() => {
                  onApply(result.rewritten_text);
                  onClose();
                }}
                className="rounded-lg bg-cyan-400 px-3 py-1 text-xs font-semibold text-slate-950 hover:bg-cyan-300"
              >
                Apply to Script
              </button>
            </div>
            <p className="text-sm font-medium text-white">{result.rewritten_text}</p>
            {result.explanation ? (
              <p className="text-xs text-slate-400 border-t border-white/10 pt-2">{result.explanation}</p>
            ) : null}

            {result.alternatives && result.alternatives.length > 0 ? (
              <div className="pt-2 border-t border-white/10 space-y-2">
                <p className="text-[11px] font-semibold text-slate-300">More Alternatives:</p>
                {result.alternatives.map((alt, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between gap-2 rounded-lg border border-white/5 bg-slate-950/60 p-2 text-xs text-slate-200"
                  >
                    <span className="flex-1">{alt}</span>
                    <button
                      type="button"
                      onClick={() => {
                        onApply(alt);
                        onClose();
                      }}
                      className="text-[11px] text-cyan-300 hover:underline shrink-0"
                    >
                      Use this
                    </button>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}
