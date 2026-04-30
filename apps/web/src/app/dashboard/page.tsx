import Link from "next/link";

const quickActions = [
  {
    title: "Upload Scripts",
    href: "/dashboard/upload-scripts",
    description: "Ingest your highest-performing content to improve model understanding.",
  },
  {
    title: "Analyze Creator DNA",
    href: "/dashboard/creator-dna",
    description: "Map your voice patterns and messaging edge.",
  },
  {
    title: "Generate New Ideas",
    href: "/dashboard/idea-lab",
    description: "Surface audience-aligned opportunities with strategic upside.",
  },
  {
    title: "Create Script",
    href: "/dashboard/script-studio",
    description: "Turn selected opportunities into ready-to-record scripts.",
  },
];

const progressItems = [
  "Step 1: Upload Scripts",
  "Step 2: Learn Your Voice",
  "Step 3: Discover Opportunities",
  "Step 4: Generate Better Content",
];

const intelligenceSignals = [
  {
    label: "Voice Profile",
    value: "82% confidence",
    context: "High clarity in pacing and narrative structure.",
  },
  {
    label: "Content Opportunity",
    value: "3 high-upside topics",
    context: "Audience interest rising in productivity systems.",
  },
  {
    label: "Script Readiness",
    value: "2 ideas ready",
    context: "You can generate scripts immediately.",
  },
];

export default function DashboardHomePage() {
  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Dashboard Home</p>
        <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">
          Welcome to your Creator Operating System
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          This is your creator intelligence command center. Build momentum by training your voice,
          identifying better opportunities, and shipping scripts with strategic clarity.
        </p>
        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {intelligenceSignals.map((signal) => (
            <article key={signal.label} className="rounded-xl border border-white/10 bg-slate-900/70 p-4">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">{signal.label}</p>
              <p className="mt-2 text-sm font-semibold text-white">{signal.value}</p>
              <p className="mt-1 text-xs text-slate-400">{signal.context}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <h2 className="text-lg font-semibold text-white md:text-xl">Strategic Actions</h2>
          <p className="text-sm text-slate-400">Recommended order: DNA first, then ideas, then scripts.</p>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {quickActions.map((action) => (
            <Link
              key={action.title}
              href={action.href}
              className="rounded-xl border border-white/10 bg-slate-900/70 p-5 transition hover:border-white/20"
            >
              <p className="text-base font-semibold text-white">{action.title}</p>
              <p className="mt-2 text-sm text-slate-300">{action.description}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <h2 className="text-lg font-semibold text-white md:text-xl">Progress</h2>
        <div className="mt-5 grid gap-3 md:grid-cols-2">
          {progressItems.map((item, index) => (
            <div key={item} className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <p className="text-sm font-medium text-slate-200">{item}</p>
                <span
                  className={`rounded-full px-2 py-1 text-xs ${
                    index === 0
                      ? "border border-cyan-300/30 bg-cyan-400/10 text-cyan-200"
                      : "border border-white/15 bg-white/5 text-slate-400"
                  }`}
                >
                  {index === 0 ? "Start here" : "Upcoming"}
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
