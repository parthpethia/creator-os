"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import type { ReactNode } from "react";

import { useUserContext } from "../../lib/auth/user-context";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { user, isLoading, authError } = useUserContext();

  useEffect(() => {
    if (!isLoading && !user) {
      router.replace("/auth/login");
    }
  }, [isLoading, router, user]);

  if (isLoading) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Restoring your CreatorOS session...</p>
      </section>
    );
  }

  if (authError) {
    return (
      <section className="rounded-2xl border border-rose-300/30 bg-rose-400/10 p-6 md:p-8">
        <p className="text-sm text-rose-100">
          Session validation failed. Please sign in again to continue.
        </p>
      </section>
    );
  }

  if (!user) return null;
  return <>{children}</>;
}
