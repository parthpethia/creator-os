import type { ReactNode } from "react";

import { DashboardSidebar } from "./dashboard-sidebar";
import { DashboardTopbar } from "./dashboard-topbar";

type DashboardShellProps = {
  children: ReactNode;
};

export function DashboardShell({ children }: DashboardShellProps) {
  return (
    <main className="relative min-h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors duration-200">
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute left-1/2 top-[-18rem] h-[38rem] w-[38rem] -translate-x-1/2 rounded-full bg-indigo-500/10 dark:bg-indigo-500/20 blur-3xl" />
        <div className="absolute right-[-9rem] top-[8rem] h-[24rem] w-[24rem] rounded-full bg-cyan-400/10 dark:bg-cyan-400/15 blur-3xl" />
      </div>

      <div className="mx-auto grid min-h-screen max-w-7xl gap-6 px-5 py-6 lg:grid-cols-[18rem_1fr] lg:px-8 lg:py-8">
        <DashboardSidebar />
        <section className="space-y-6">
          <DashboardTopbar />
          {children}
        </section>
      </div>
    </main>
  );
}
