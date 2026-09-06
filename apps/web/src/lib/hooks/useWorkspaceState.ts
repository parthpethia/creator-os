"use client";

import { useEffect, useState, useCallback } from "react";
import { useUserContext } from "../auth/user-context";
import { getWorkspaceState, updateWorkspaceState } from "../api/workspace";
import type { WorkspaceStateOut, WorkspaceStateUpdateIn } from "../api/types";

export function useWorkspaceState() {
  const { user, session } = useUserContext();
  const [workspaceState, setWorkspaceState] = useState<WorkspaceStateOut | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchState = useCallback(async () => {
    const authToken = session?.access_token;
    if (!user || !authToken) {
      setIsLoading(false);
      return;
    }

    try {
      setIsLoading(true);
      setError(null);
      const data = await getWorkspaceState({ authToken });
      setWorkspaceState(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace state");
    } finally {
      setIsLoading(false);
    }
  }, [user, session?.access_token]);

  useEffect(() => {
    void fetchState();
  }, [fetchState]);

  const updateState = useCallback(
    async (updates: WorkspaceStateUpdateIn) => {
      const authToken = session?.access_token;
      if (!user || !authToken) return;

      // Optimistic update
      setWorkspaceState((prev) => (prev ? { ...prev, ...updates } : null));

      try {
        const updated = await updateWorkspaceState(updates, { authToken });
        setWorkspaceState(updated);
        return updated;
      } catch (err) {
        // Rollback / refetch on failure
        void fetchState();
        throw err;
      }
    },
    [user, session?.access_token, fetchState]
  );

  return {
    workspaceState,
    isLoading,
    error,
    refetch: fetchState,
    updateState,
  };
}
