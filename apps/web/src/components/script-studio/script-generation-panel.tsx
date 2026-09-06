"use client";

import type { IdeaFormat } from "../ideas/idea-types";
import type { ScriptSections } from "./script-studio-types";

type ScriptGenerationPanelProps = {
  format: IdeaFormat;
  title?: string;
  hook?: string;
  body?: string;
  cta?: string;
  bRoll?: string[];
  sections?: ScriptSections[];
  onChangeTitle?: (val: string) => void;
  onChangeHook?: (val: string) => void;
  onChangeBody?: (val: string) => void;
  onChangeCta?: (val: string) => void;
  onChangeBRoll?: (val: string[]) => void;
  onOpenAiModal?: (section: "hook" | "body" | "cta", currentText: string) => void;
  saveStatus?: "saved" | "saving" | "unsaved";
};

export function ScriptGenerationPanel({
  format,
  title = "",
  hook = "",
  body = "",
  cta = "",
  bRoll = [],
  sections,
  onChangeTitle,
  onChangeHook,
  onChangeBody,
  onChangeCta,
  onChangeBRoll,
  onOpenAiModal,
  saveStatus = "saved",
}: ScriptGenerationPanelProps) {
  const isEditable = Boolean(onChangeHook || onChangeBody || onChangeCta);

  const getWordCount = (text: string) => {
    return text.trim() ? text.trim().split(/\s+/).length : 0;
  };

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
      {/* Header with Save Status */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Interactive Script Studio</p>
          <h3 className="mt-1 text-lg font-semibold text-white">{format} Script Editor</h3>
        </div>

        <div className="flex items-center gap-2">
          {saveStatus === "saving" ? (
            <span className="flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs text-amber-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-amber-400" />
              Saving changes...
            </span>
          ) : saveStatus === "unsaved" ? (
            <span className="flex items-center gap-1.5 rounded-full border border-slate-500/30 bg-slate-500/10 px-3 py-1 text-xs text-slate-400">
              <span className="h-2 w-2 rounded-full bg-slate-400" />
              Unsaved changes
            </span>
          ) : (
            <span className="flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Saved to cloud
            </span>
          )}
        </div>
      </div>

      {isEditable ? (
        <div className="mt-6 space-y-6">
          {/* Title Editor */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-1.5">
              Script Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => onChangeTitle?.(e.target.value)}
              placeholder="Script Title..."
              className="w-full rounded-xl border border-white/10 bg-slate-950 px-3.5 py-2.5 text-sm font-medium text-white focus:border-cyan-400 focus:outline-none"
            />
          </div>

          {/* Hook Editor */}
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-cyan-300">Hook (First 3 Seconds)</span>
                <span className="text-[11px] text-slate-400">({getWordCount(hook)} words)</span>
              </div>
              {onOpenAiModal ? (
                <button
                  type="button"
                  onClick={() => onOpenAiModal("hook", hook)}
                  className="rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-1 text-xs font-medium text-cyan-300 hover:bg-cyan-400/20 transition"
                >
                  AI Refine Hook
                </button>
              ) : null}
            </div>
            <textarea
              rows={2}
              value={hook}
              onChange={(e) => onChangeHook?.(e.target.value)}
              placeholder="Your opening hook..."
              className="w-full rounded-lg border border-white/10 bg-slate-950/80 p-3 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
            />
          </div>

          {/* Body Editor */}
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-200">Main Narrative Body</span>
                <span className="text-[11px] text-slate-400">({getWordCount(body)} words)</span>
              </div>
              {onOpenAiModal ? (
                <button
                  type="button"
                  onClick={() => onOpenAiModal("body", body)}
                  className="rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-1 text-xs font-medium text-cyan-300 hover:bg-cyan-400/20 transition"
                >
                  AI Refine Body
                </button>
              ) : null}
            </div>
            <textarea
              rows={9}
              value={body}
              onChange={(e) => onChangeBody?.(e.target.value)}
              placeholder="Script body with transitions, storytelling, and key insights..."
              className="w-full rounded-lg border border-white/10 bg-slate-950/80 p-3 text-sm leading-relaxed text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
            />
          </div>

          {/* CTA Editor */}
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-emerald-300">Call to Action (CTA)</span>
                <span className="text-[11px] text-slate-400">({getWordCount(cta)} words)</span>
              </div>
              {onOpenAiModal ? (
                <button
                  type="button"
                  onClick={() => onOpenAiModal("cta", cta)}
                  className="rounded-lg border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-1 text-xs font-medium text-cyan-300 hover:bg-cyan-400/20 transition"
                >
                  AI Refine CTA
                </button>
              ) : null}
            </div>
            <input
              type="text"
              value={cta}
              onChange={(e) => onChangeCta?.(e.target.value)}
              placeholder="e.g. Comment 'SYSTEM' below for our full automation guide..."
              className="w-full rounded-lg border border-white/10 bg-slate-950/80 p-3 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
            />
          </div>

          {/* Visual Cues / B-Roll direction */}
          {bRoll && bRoll.length > 0 ? (
            <div className="rounded-xl border border-white/10 bg-slate-900/40 p-4 space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-indigo-300">Visual & B-Roll Direction</span>
              <ul className="mt-1 space-y-1 text-xs text-slate-300 list-disc list-inside">
                {bRoll.map((note, idx) => (
                  <li key={idx}>{note}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : (
        /* Fallback read-only view if no handlers provided */
        <div className="mt-4 space-y-3">
          {sections?.map((section) => (
            <article key={section.heading} className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
              <p className="text-sm font-semibold text-slate-100">{section.heading}</p>
              <ul className="mt-2 space-y-1.5">
                {section.items.map((item) => (
                  <li key={item} className="text-sm text-slate-300">
                    - {item}
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
