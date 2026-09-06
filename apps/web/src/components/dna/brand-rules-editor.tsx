"use client";

import { useState } from "react";

interface BrandRulesEditorProps {
  initialBrandRules?: string[];
  initialAvoidWords?: string[];
  initialPreferredWords?: string[];
  onSave: (data: {
    brand_rules: string[];
    avoid_words: string[];
    preferred_words: string[];
  }) => Promise<void>;
  isSaving?: boolean;
}

const DEFAULT_SUGGESTIONS = [
  "Keep hooks under 12 words",
  "Never say 'guys' or 'what's up'",
  "Always provide a concrete example",
  "No generic motivational fluff",
  "Include at least one specific metric or number",
  "Conclude with a clear, single call to action",
];

export function BrandRulesEditor({
  initialBrandRules = [],
  initialAvoidWords = [],
  initialPreferredWords = [],
  onSave,
  isSaving = false,
}: BrandRulesEditorProps) {
  const [brandRules, setBrandRules] = useState<string[]>(initialBrandRules);
  const [avoidWords, setAvoidWords] = useState<string[]>(initialAvoidWords);
  const [preferredWords, setPreferredWords] = useState<string[]>(initialPreferredWords);

  const [newRule, setNewRule] = useState("");
  const [newAvoidWord, setNewAvoidWord] = useState("");
  const [newPreferredWord, setNewPreferredWord] = useState("");
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const handleAddRule = (ruleText?: string) => {
    const text = (ruleText ?? newRule).trim();
    if (!text || brandRules.includes(text)) return;
    setBrandRules((prev) => [...prev, text]);
    if (!ruleText) setNewRule("");
    setSaveSuccess(false);
  };

  const handleRemoveRule = (index: number) => {
    setBrandRules((prev) => prev.filter((_, i) => i !== index));
    setSaveSuccess(false);
  };

  const handleAddAvoidWord = () => {
    const text = newAvoidWord.trim();
    if (!text || avoidWords.includes(text)) return;
    setAvoidWords((prev) => [...prev, text]);
    setNewAvoidWord("");
    setSaveSuccess(false);
  };

  const handleRemoveAvoidWord = (index: number) => {
    setAvoidWords((prev) => prev.filter((_, i) => i !== index));
    setSaveSuccess(false);
  };

  const handleAddPreferredWord = () => {
    const text = newPreferredWord.trim();
    if (!text || preferredWords.includes(text)) return;
    setPreferredWords((prev) => [...prev, text]);
    setNewPreferredWord("");
    setSaveSuccess(false);
  };

  const handleRemovePreferredWord = (index: number) => {
    setPreferredWords((prev) => prev.filter((_, i) => i !== index));
    setSaveSuccess(false);
  };

  const handleSave = async () => {
    setSaveError(null);
    setSaveSuccess(false);
    try {
      await onSave({
        brand_rules: brandRules,
        avoid_words: avoidWords,
        preferred_words: preferredWords,
      });
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Failed to save brand rules");
    }
  };

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Custom Brand Rules & Editorial Guardrails</h2>
          <p className="text-xs text-slate-400">
            Rules and vocabulary defined here are strictly enforced by the AI during script generation.
          </p>
        </div>
        <button
          type="button"
          onClick={handleSave}
          disabled={isSaving}
          className="mt-3 sm:mt-0 inline-flex items-center justify-center rounded-xl bg-cyan-400 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:opacity-50"
        >
          {isSaving ? "Saving..." : "Save Guardrails"}
        </button>
      </div>

      {saveSuccess ? (
        <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
          Guardrails saved successfully and versioned in Creator DNA!
        </div>
      ) : null}

      {saveError ? (
        <div className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {saveError}
        </div>
      ) : null}

      {/* Brand Rules */}
      <div className="mt-6 space-y-3">
        <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300">
          Strict Rules & Constraints
        </label>
        <div className="space-y-2">
          {brandRules.length === 0 ? (
            <p className="text-xs italic text-slate-500">No custom rules added yet. Add rules below or select from recommendations.</p>
          ) : (
            brandRules.map((rule, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between rounded-xl border border-white/10 bg-slate-900/60 px-3.5 py-2.5 text-xs text-slate-200"
              >
                <span>{rule}</span>
                <button
                  type="button"
                  onClick={() => handleRemoveRule(idx)}
                  className="text-slate-400 hover:text-rose-400 text-sm font-bold ml-2 transition"
                >
                  &times;
                </button>
              </div>
            ))
          )}
        </div>

        {/* Input to add custom rule */}
        <div className="flex gap-2">
          <input
            type="text"
            value={newRule}
            onChange={(e) => setNewRule(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                handleAddRule();
              }
            }}
            placeholder="e.g. Keep hooks under 12 words"
            className="flex-1 rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-xs text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
          />
          <button
            type="button"
            onClick={() => handleAddRule()}
            className="rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-white hover:bg-white/10"
          >
            Add Rule
          </button>
        </div>

        {/* Quick suggestions */}
        <div className="pt-1">
          <p className="text-[11px] text-slate-400 mb-1.5">Recommended guardrails (click to add):</p>
          <div className="flex flex-wrap gap-1.5">
            {DEFAULT_SUGGESTIONS.filter((s) => !brandRules.includes(s)).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => handleAddRule(s)}
                className="rounded-lg border border-white/10 bg-slate-900/80 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400/40 hover:text-cyan-200 transition"
              >
                + {s}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Avoid Words vs Preferred Words Grid */}
      <div className="mt-6 grid gap-6 sm:grid-cols-2">
        {/* Avoid Words */}
        <div className="space-y-3">
          <label className="block text-xs font-semibold uppercase tracking-wider text-rose-300/90">
            Forbidden Words & Phrases
          </label>
          <div className="flex flex-wrap gap-1.5 min-h-[36px]">
            {avoidWords.map((word, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-500/20 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-300"
              >
                {word}
                <button
                  type="button"
                  onClick={() => handleRemoveAvoidWord(idx)}
                  className="hover:text-white ml-0.5"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={newAvoidWord}
              onChange={(e) => setNewAvoidWord(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAddAvoidWord();
                }
              }}
              placeholder="e.g. guys, hustle, guru"
              className="flex-1 rounded-xl border border-white/10 bg-slate-950/60 px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:border-rose-400 focus:outline-none"
            />
            <button
              type="button"
              onClick={handleAddAvoidWord}
              className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
            >
              Add
            </button>
          </div>
        </div>

        {/* Preferred Words */}
        <div className="space-y-3">
          <label className="block text-xs font-semibold uppercase tracking-wider text-emerald-300/90">
            Preferred Vocabulary
          </label>
          <div className="flex flex-wrap gap-1.5 min-h-[36px]">
            {preferredWords.map((word, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-300"
              >
                {word}
                <button
                  type="button"
                  onClick={() => handleRemovePreferredWord(idx)}
                  className="hover:text-white ml-0.5"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={newPreferredWord}
              onChange={(e) => setNewPreferredWord(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAddPreferredWord();
                }
              }}
              placeholder="e.g. leverage, operational, signal"
              className="flex-1 rounded-xl border border-white/10 bg-slate-950/60 px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:border-emerald-400 focus:outline-none"
            />
            <button
              type="button"
              onClick={handleAddPreferredWord}
              className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-200 hover:bg-emerald-500/20"
            >
              Add
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
