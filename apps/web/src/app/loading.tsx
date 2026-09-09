import { Logo } from "../components/brand/logo";

export default function RootLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 dark:bg-slate-950 transition-colors duration-200">
      <div className="flex flex-col items-center gap-4 text-center">
        <Logo height={44} priority />
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-300 dark:border-white/20 border-t-cyan-500 dark:border-t-cyan-300" />
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Loading workspace...</p>
      </div>
    </main>
  );
}
