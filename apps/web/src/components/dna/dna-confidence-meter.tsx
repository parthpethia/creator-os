type DnaConfidenceMeterProps = {
  score: number;
  bandLabel?: string;
};

function getBand(score: number) {
  if (score >= 90) return "Elite signal fidelity";
  if (score >= 80) return "High strategic confidence";
  if (score >= 70) return "Strong directional confidence";
  return "Early intelligence profile";
}

export function DnaConfidenceMeter({ score, bandLabel }: DnaConfidenceMeterProps) {
  const normalized = Math.max(0, Math.min(100, score));
  const resolvedBand = bandLabel ?? getBand(normalized);

  return (
    <div className="rounded-2xl border border-white/10 bg-slate-900/60 p-5">
      <p className="text-xs uppercase tracking-[0.14em] text-slate-400">DNA Confidence Meter</p>
      <p className="mt-2 text-3xl font-semibold text-white">{normalized}%</p>
      <p className="mt-1 text-sm text-cyan-200">{resolvedBand}</p>
      <div className="mt-4 h-3 w-full rounded-full bg-slate-800">
        <div
          className="h-3 rounded-full bg-gradient-to-r from-cyan-300 via-indigo-300 to-emerald-300"
          style={{ width: `${normalized}%` }}
        />
      </div>
      <p className="mt-3 text-sm leading-relaxed text-slate-300">
        Confidence increases as CreatorOS ingests more scripts across different formats.
      </p>
    </div>
  );
}
