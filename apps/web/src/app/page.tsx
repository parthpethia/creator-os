export default function HomePage() {
  const steps = [
    {
      title: "Upload Your Scripts",
      description: "Bring your best-performing scripts, drafts, and long-form notes into one intelligence layer.",
    },
    {
      title: "Learn Your Creator DNA",
      description: "CreatorOS maps your voice, narrative rhythm, and signature patterns into a reusable profile.",
    },
    {
      title: "Discover Better Ideas",
      description: "Get high-leverage concepts aligned to your niche, audience intent, and content goals.",
    },
    {
      title: "Generate Scripts in Your Voice",
      description: "Produce ready-to-record scripts that sound unmistakably like you, not generic AI copy.",
    },
  ];

  const benefits = [
    {
      title: "Personalized",
      description:
        "CreatorOS learns your tone, pacing, and structure so every output feels authentically yours.",
    },
    {
      title: "Strategic",
      description:
        "Go beyond random prompts with focused content ideas tailored to your audience and goals.",
    },
    {
      title: "Built for creators",
      description:
        "From research to script generation, every workflow is designed around creator velocity and quality.",
    },
  ];

  return (
    <main className="relative min-h-screen overflow-hidden bg-slate-950 text-slate-100">
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-[-16rem] h-[40rem] w-[40rem] -translate-x-1/2 rounded-full bg-indigo-500/25 blur-3xl" />
        <div className="absolute right-[-6rem] top-[8rem] h-[24rem] w-[24rem] rounded-full bg-cyan-400/20 blur-3xl" />
        <div className="absolute left-[-8rem] top-[20rem] h-[22rem] w-[22rem] rounded-full bg-fuchsia-500/15 blur-3xl" />
      </div>

      <section className="mx-auto max-w-6xl px-6 pb-16 pt-24 md:px-10 md:pt-32">
        <div className="mx-auto max-w-5xl text-center">
          <p className="inline-flex rounded-full border border-white/15 bg-white/5 px-4 py-1 text-xs uppercase tracking-[0.18em] text-slate-300">
            CreatorOS
          </p>
          <h1 className="mt-6 text-balance bg-gradient-to-r from-white via-slate-100 to-slate-400 bg-clip-text text-4xl font-semibold leading-tight text-transparent md:text-7xl">
            Your AI Operating System for Content Creation
          </h1>
          <p className="mx-auto mt-6 max-w-3xl text-pretty text-base leading-relaxed text-slate-300 md:text-xl">
            Upload your past content, discover better ideas, and generate scripts in your voice.
          </p>
          <p className="mx-auto mt-4 max-w-2xl text-sm text-slate-400 md:text-base">
            Stop staring at blank pages. Build a repeatable creative engine that turns your history into your edge.
          </p>
          <div className="mt-10 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <a
              href="/auth/signup"
              className="inline-flex items-center justify-center rounded-xl bg-white px-7 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
            >
              Get Started
            </a>
            <a
              href="#how-it-works"
              className="inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/5 px-7 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10"
            >
              See How It Works
            </a>
          </div>
          <div className="mt-12 grid gap-3 text-left sm:grid-cols-3">
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Creator DNA</p>
              <p className="mt-2 text-sm text-slate-200">Train on your proven voice patterns</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Idea Intelligence</p>
              <p className="mt-2 text-sm text-slate-200">Find ideas with strategic upside</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Script Studio</p>
              <p className="mt-2 text-sm text-slate-200">Generate ready-to-publish scripts faster</p>
            </div>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="mx-auto max-w-6xl px-6 py-14 md:px-10">
        <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 backdrop-blur md:p-10">
          <h2 className="text-2xl font-semibold text-white md:text-3xl">How It Works</h2>
          <p className="mt-3 max-w-2xl text-slate-300">
            A focused workflow designed to convert your creative history into consistent, high-performing output.
          </p>
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            {steps.map((step, index) => (
              <div
                key={step.title}
                className="rounded-xl border border-white/10 bg-slate-900/70 p-5 transition hover:border-white/20"
              >
                <p className="text-xs font-medium uppercase tracking-[0.16em] text-cyan-300">
                  Step {index + 1}
                </p>
                <p className="mt-2 text-lg font-medium text-white">{step.title}</p>
                <p className="mt-2 text-sm leading-relaxed text-slate-300">{step.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-16 md:px-10">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-semibold text-white md:text-3xl">Why CreatorOS</h2>
          <p className="mt-3 text-slate-300">
            Category-defining creators win with systems, not bursts of inspiration. CreatorOS gives you that system.
          </p>
        </div>
        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {benefits.map((benefit) => (
            <article
              key={benefit.title}
              className="rounded-2xl border border-white/10 bg-gradient-to-b from-white/10 to-white/0 p-6"
            >
              <h3 className="text-lg font-semibold text-white">{benefit.title}</h3>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">{benefit.description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer className="mx-auto mt-8 max-w-6xl border-t border-white/10 px-6 py-10 md:px-10">
        <div className="flex flex-col items-center justify-between gap-4 text-sm text-slate-400 md:flex-row">
          <p>© {new Date().getFullYear()} CreatorOS. All rights reserved.</p>
          <p>Built for creators building the next category leaders.</p>
        </div>
      </footer>
    </main>
  );
}
