import { useState } from "react";

type ManualScriptInputProps = {
  onAddScript: (scriptText: string) => void;
};

export function ManualScriptInput({ onAddScript }: ManualScriptInputProps) {
  const [value, setValue] = useState("");

  const handleAddScript = () => {
    const trimmed = value.trim();
    if (!trimmed) {
      return;
    }
    onAddScript(trimmed);
    setValue("");
  };

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Paste script manually</p>
      <p className="mt-1 text-sm text-slate-400">Great for quick onboarding or copying from notes.</p>
      <textarea
        value={value}
        onChange={(event) => setValue(event.target.value)}
        rows={6}
        placeholder="Paste a past script here..."
        className="mt-4 w-full rounded-xl border border-white/10 bg-slate-900/80 px-4 py-3 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-300/70"
      />
      <button
        type="button"
        onClick={handleAddScript}
        className="mt-3 inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/5 px-5 py-2.5 text-sm font-medium text-slate-100 transition hover:bg-white/10"
      >
        Add pasted script
      </button>
    </section>
  );
}
