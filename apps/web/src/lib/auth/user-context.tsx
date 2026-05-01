"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import type { Session, User } from "@supabase/supabase-js";

import { getSupabaseBrowserClient } from "../supabase/client";
import { clearContinuityForUser, clearLegacyContinuityKeys } from "../continuity/storage";

type AuthContextValue = {
  user: User | null;
  session: Session | null;
  isLoading: boolean;
  authError: string | null;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function UserContextProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    let unsubscribe = () => {};

    const bootstrap = async () => {
      try {
        const supabase = getSupabaseBrowserClient();
        const { data, error } = await supabase.auth.getSession();
        if (error) {
          setAuthError(error.message);
        }
        if (!isMounted) return;
        setSession(data.session);
        setUser(data.session?.user ?? null);
      } catch (error) {
        if (!isMounted) return;
        setAuthError(error instanceof Error ? error.message : "Failed to initialize auth session.");
      } finally {
        if (isMounted) setIsLoading(false);
      }
    };

    void bootstrap();

    try {
      const {
        data: { subscription },
      } = getSupabaseBrowserClient().auth.onAuthStateChange((_event, nextSession) => {
        setAuthError(null);
        setSession(nextSession);
        setUser(nextSession?.user ?? null);
        setIsLoading(false);
      });
      unsubscribe = () => subscription.unsubscribe();
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Auth client failed to initialize.");
      setIsLoading(false);
    }

    return () => {
      isMounted = false;
      unsubscribe();
    };
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      session,
      isLoading,
      authError,
      signOut: async () => {
        const userId = user?.id;
        const supabase = getSupabaseBrowserClient();
        const { error } = await supabase.auth.signOut();
        if (error) {
          throw new Error(error.message);
        }

        // Shared device safety: remove continuity state for the signed-out user.
        if (userId) {
          clearContinuityForUser(userId);
        }
        clearLegacyContinuityKeys();
      },
    }),
    [authError, isLoading, session, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useUserContext(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useUserContext must be used within UserContextProvider.");
  }
  return context;
}
