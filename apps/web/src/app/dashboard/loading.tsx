export default function DashboardLoading() {
  return (
    <div className="space-y-6">
      {/* Hero skeleton */}
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <div className="h-3 w-24 animate-pulse rounded bg-white/10" />
        <div className="mt-4 h-7 w-64 animate-pulse rounded bg-white/10" />
        <div className="mt-3 h-4 w-96 max-w-full animate-pulse rounded bg-white/10" />
        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
              <div className="h-3 w-20 animate-pulse rounded bg-white/10" />
              <div className="mt-3 h-4 w-32 animate-pulse rounded bg-white/10" />
              <div className="mt-2 h-3 w-40 animate-pulse rounded bg-white/10" />
            </div>
          ))}
        </div>
      </section>

      {/* Actions skeleton */}
      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <div className="h-5 w-40 animate-pulse rounded bg-white/10" />
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="rounded-xl border border-white/10 bg-slate-900/70 p-5">
              <div className="h-4 w-28 animate-pulse rounded bg-white/10" />
              <div className="mt-3 h-3 w-48 animate-pulse rounded bg-white/10" />
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
