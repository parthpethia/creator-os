import type { IdeaFormat } from "../ideas/idea-types";
import type { ScriptSections } from "./script-studio-types";

type ScriptGenerationPanelProps = {
  format: IdeaFormat;
  sections: ScriptSections[];
};

export function ScriptGenerationPanel({ format, sections }: ScriptGenerationPanelProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
      <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Script Generation Panel</p>
      <h3 className="mt-2 text-lg font-semibold text-white">{format} script structure</h3>

      <div className="mt-4 space-y-3">
        {sections.map((section) => (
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
    </section>
  );
}
