type PrimaryButtonProps = {
  label: string;
};

export function PrimaryButton({ label }: PrimaryButtonProps) {
  return (
    <button
      type="submit"
      className="inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
    >
      {label}
    </button>
  );
}

type GoogleButtonProps = {
  label: string;
};

export function GoogleButton({ label }: GoogleButtonProps) {
  return (
    <button
      type="button"
      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10"
    >
      <span className="text-base leading-none">G</span>
      {label}
    </button>
  );
}
