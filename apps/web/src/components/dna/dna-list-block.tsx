type DnaListBlockProps = {
  items: string[];
  tone?: "default" | "opportunity";
};

export function DnaListBlock({ items, tone = "default" }: DnaListBlockProps) {
  const dotClass = tone === "opportunity" ? "bg-amber-300" : "bg-cyan-300";

  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-3 rounded-xl border border-white/10 bg-slate-900/50 px-4 py-3">
          <span className={`mt-1.5 h-2 w-2 rounded-full ${dotClass}`} />
          <span className="text-sm text-slate-200">{item}</span>
        </li>
      ))}
    </ul>
  );
}
