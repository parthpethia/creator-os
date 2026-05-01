import type { ScriptIdeaContext } from "./script-studio-types";

type SelectedIdeaContextProps = {
  idea: ScriptIdeaContext;
};

export function SelectedIdeaContext({ idea }: SelectedIdeaContextProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-5 md:p-6">
      <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Selected Idea Context</p>
      <h2 className="mt-2 text-xl font-semibold text-white">{idea.topicTitle}</h2>
      <p className="mt-3 text-sm text-slate-200">
        <span className="font-medium text-cyan-200">Hook angle: </span>
        {idea.hookAngle}
      </p>
      <p className="mt-2 text-sm text-slate-300">
        <span className="font-medium text-slate-200">Why it fits your Creator DNA: </span>
        {idea.whyFitsDna}
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        <span className="rounded-full border border-white/15 bg-white/5 px-2.5 py-1 text-xs text-slate-200">
          {idea.format}
        </span>
        <span className="rounded-full border border-cyan-300/30 bg-cyan-400/10 px-2.5 py-1 text-xs text-cyan-100">
          {idea.goal}
        </span>
      </div>
    </section>
  );
}
