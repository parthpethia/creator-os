type VoiceMatchIndicatorsProps = {
  toneMatch: number;
  hookMatch: number;
  strategicAlignment: number;
};

function Meter({ label, value }: { label: string; value: number }) {
  const bounded = Math.max(0, Math.min(100, value));
  return (
    <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-slate-200">{label}</p>
        <p className="text-sm font-semibold text-white">{bounded}%</p>
      </div>
      <div className="mt-2 h-2 w-full rounded-full bg-slate-800">
        <div className="h-2 rounded-full bg-gradient-to-r from-cyan-300 to-emerald-300" style={{ width: `${bounded}%` }} />
      </div>
    </div>
  );
}

export function VoiceMatchIndicators({ toneMatch, hookMatch, strategicAlignment }: VoiceMatchIndicatorsProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Creator Voice Match</p>
      <div className="mt-4 space-y-3">
        <Meter label="Tone Match" value={toneMatch} />
        <Meter label="Hook Match" value={hookMatch} />
        <Meter label="Strategic Alignment" value={strategicAlignment} />
      </div>
    </section>
  );
}
