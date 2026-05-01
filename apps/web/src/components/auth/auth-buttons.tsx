type PrimaryButtonProps = {
  label: string;
  disabled?: boolean;
};

export function PrimaryButton({ label, disabled = false }: PrimaryButtonProps) {
  return (
    <button
      type="submit"
      disabled={disabled}
      className="inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
    >
      {label}
    </button>
  );
}

type GoogleButtonProps = {
  label: string;
  onClick?: () => void;
  disabled?: boolean;
};

export function GoogleButton({ label, onClick, disabled = false }: GoogleButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-60"
    >
      <span className="text-base leading-none">G</span>
      {label}
    </button>
  );
}
