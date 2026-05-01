import type { IdeaFormat } from "../ideas/idea-types";

type FormatSelectorProps = {
  format: IdeaFormat;
  onChange: (format: IdeaFormat) => void;
};

const formats: IdeaFormat[] = ["Short-form", "Long-form", "Carousel", "Thread"];

export function FormatSelector({ format, onChange }: FormatSelectorProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Format Selector</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        {formats.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => onChange(item)}
            className={`rounded-xl border px-4 py-2.5 text-sm font-medium transition ${
              format === item
                ? "border-cyan-300/40 bg-cyan-400/10 text-cyan-100"
                : "border-white/15 bg-white/5 text-slate-200 hover:bg-white/10"
            }`}
          >
            {item}
          </button>
        ))}
      </div>
    </section>
  );
}
