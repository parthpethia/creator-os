type PrimaryButtonProps = {
  label: string;
  disabled?: boolean;
};

export function PrimaryButton({ label, disabled = false }: PrimaryButtonProps) {
  return (
    <button
      type="submit"
      disabled={disabled}
      className="inline-flex w-full items-center justify-center rounded-xl bg-slate-900 text-white shadow-md hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-200 px-5 py-3 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-60"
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
      className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 hover:text-slate-900 dark:border-white/20 dark:bg-white/5 dark:text-slate-100 dark:hover:bg-white/10 dark:shadow-none px-5 py-3 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-60"
    >
      <span className="text-base leading-none font-bold text-indigo-500 dark:text-cyan-400">G</span>
      {label}
    </button>
  );
}
