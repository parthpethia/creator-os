type DashboardPlaceholderPageProps = {
  eyebrow: string;
  title: string;
  description: string;
};

export function DashboardPlaceholderPage({ eyebrow, title, description }: DashboardPlaceholderPageProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
      <p className="text-xs uppercase tracking-[0.16em] text-slate-400">{eyebrow}</p>
      <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">{title}</h1>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-slate-300 md:text-base">{description}</p>
      <div className="mt-6 rounded-xl border border-dashed border-white/20 bg-slate-900/40 p-5">
        <p className="text-sm text-slate-400">
          Placeholder module ready. Wire business logic, data fetching, and actions in the next iteration.
        </p>
      </div>
    </section>
  );
}
