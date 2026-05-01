type ScriptControlsProps = {
  isGenerating: boolean;
  isViralMode: boolean;
  isAuthorityMode: boolean;
  onGenerate: () => void;
  onRegenerate: () => void;
  onToggleViralMode: () => void;
  onToggleAuthorityMode: () => void;
  onSaveDraft: () => void;
  onExport: () => void;
  onPublish?: () => void;
  isPublished?: boolean;
};

export function ScriptControls({
  isGenerating,
  isViralMode,
  isAuthorityMode,
  onGenerate,
  onRegenerate,
  onToggleViralMode,
  onToggleAuthorityMode,
  onSaveDraft,
  onExport,
  onPublish,
  isPublished,
}: ScriptControlsProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Script Controls</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <button
          type="button"
          onClick={onGenerate}
          disabled={isGenerating}
          className="rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isGenerating ? "Generating..." : "Generate Script"}
        </button>
        <button
          type="button"
          onClick={onRegenerate}
          disabled={isGenerating}
          className="rounded-xl border border-white/20 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-100 transition hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-60"
        >
          Regenerate
        </button>
        <button
          type="button"
          onClick={onToggleViralMode}
          className={`rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
            isViralMode
              ? "border-cyan-300/40 bg-cyan-400/10 text-cyan-100"
              : "border-white/20 bg-white/5 text-slate-100 hover:bg-white/10"
          }`}
        >
          Make More Viral
        </button>
        <button
          type="button"
          onClick={onToggleAuthorityMode}
          className={`rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
            isAuthorityMode
              ? "border-indigo-300/40 bg-indigo-400/10 text-indigo-100"
              : "border-white/20 bg-white/5 text-slate-100 hover:bg-white/10"
          }`}
        >
          Make More Authority-Driven
        </button>
        <button
          type="button"
          onClick={onSaveDraft}
          className="rounded-xl border border-white/20 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-100 hover:bg-white/10"
        >
          Save Draft
        </button>
        <button
          type="button"
          onClick={onExport}
          className="rounded-xl border border-white/20 bg-white/5 px-4 py-2.5 text-sm font-semibold text-slate-100 hover:bg-white/10"
        >
          Export
        </button>
        {onPublish && (
          <button
            type="button"
            onClick={onPublish}
            disabled={isPublished}
            className={`col-span-2 rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
              isPublished
                ? "border-emerald-300/40 bg-emerald-400/10 text-emerald-100 opacity-60 cursor-not-allowed"
                : "border-emerald-500/50 bg-emerald-500/20 text-emerald-200 hover:bg-emerald-500/30"
            }`}
          >
            {isPublished ? "Published & Tracking Performance" : "Publish & Track Performance"}
          </button>
        )}
      </div>
    </section>
  );
}
