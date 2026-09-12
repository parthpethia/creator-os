type Option = {
  value: string;
  label: string;
};

type AuthSelectProps = {
  id: string;
  label: string;
  options: Option[];
};

export function AuthSelect({ id, label, options }: AuthSelectProps) {
  return (
    <div className="space-y-2">
      <label htmlFor={id} className="text-sm font-semibold text-slate-700 dark:text-slate-200">
        {label}
      </label>
      <select
        id={id}
        name={id}
        defaultValue=""
        className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 shadow-sm outline-none transition focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500 dark:border-white/15 dark:bg-slate-900/80 dark:text-slate-100 dark:shadow-none dark:focus:border-cyan-300/70 dark:focus:ring-0"
      >
        <option value="" disabled>
          Select an option
        </option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}
