import type { ReactNode } from "react";

type DnaSectionCardProps = {
  title: string;
  subtitle?: string;
  children: ReactNode;
};

export function DnaSectionCard({ title, subtitle, children }: DnaSectionCardProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
      <h2 className="text-lg font-semibold text-white md:text-xl">{title}</h2>
      {subtitle ? <p className="mt-2 text-sm text-slate-400">{subtitle}</p> : null}
      <div className="mt-4">{children}</div>
    </section>
  );
}
