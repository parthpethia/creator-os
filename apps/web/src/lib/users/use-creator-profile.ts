"use client";

import { useEffect, useMemo, useState } from "react";

import { useUserContext } from "../auth/user-context";
import { getSupabaseBrowserClient } from "../supabase/client";
import {
  formatNicheLabel,
  formatPlatformLabel,
  getPublicUserProfile,
  type PublicUserProfile,
} from "./profile";

export type CreatorProfileView = {
  displayName: string | null;
  email: string | null;
  platform: string | null;
  niche: string | null;
  platformLabel: string | null;
  nicheLabel: string | null;
};

function inferNameFromEmail(email: string | null | undefined): string | null {
  if (!email) return null;
  const at = email.indexOf("@");
  const local = at === -1 ? email : email.slice(0, at);
  const cleaned = local.replace(/[._-]+/g, " ").trim();
  if (!cleaned) return null;
  return cleaned
    .split(/\s+/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function useCreatorProfile(): {
  profile: CreatorProfileView | null;
  rawProfile: PublicUserProfile | null;
  isLoading: boolean;
  error: string | null;
} {
  const { user, isLoading: isAuthLoading } = useUserContext();
  const [rawProfile, setRawProfile] = useState<PublicUserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const userId = user?.id;
    if (!userId) {
      setRawProfile(null);
      setIsLoading(false);
      setError(null);
      return;
    }

    let isActive = true;
    const run = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const supabase = getSupabaseBrowserClient();
        const result = await getPublicUserProfile(supabase, userId);
        if (!isActive) return;
        setRawProfile(result);
      } catch (e) {
        if (!isActive) return;
        setRawProfile(null);
        setError(e instanceof Error ? e.message : "Unable to load creator profile.");
      } finally {
        if (isActive) setIsLoading(false);
      }
    };

    void run();
    return () => {
      isActive = false;
    };
  }, [user?.id]);

  const profile = useMemo<CreatorProfileView | null>(() => {
    if (!user) return null;

    const metadata = (user.user_metadata ?? {}) as Record<string, unknown>;
    const metaName = typeof metadata.display_name === "string" ? metadata.display_name : null;
    const metaPlatform = typeof metadata.primary_platform === "string" ? metadata.primary_platform : null;
    const metaNiche = typeof metadata.primary_niche === "string" ? metadata.primary_niche : null;

    const rawEmail = rawProfile?.email ?? null;
    const email = rawEmail?.endsWith("@creatoros.local") ? (user.email ?? null) : (rawEmail ?? user.email ?? null);

    const rawDisplayName = rawProfile?.display_name ?? null;
    const displayName = rawDisplayName === "Creator" ? (metaName ?? inferNameFromEmail(email)) : (rawDisplayName ?? metaName ?? inferNameFromEmail(email));

    const platform = rawProfile?.primary_platform ?? metaPlatform;
    const niche = rawProfile?.primary_niche ?? metaNiche;

    return {
      displayName,
      email,
      platform,
      niche,
      platformLabel: formatPlatformLabel(platform),
      nicheLabel: formatNicheLabel(niche),
    };
  }, [rawProfile?.display_name, rawProfile?.email, rawProfile?.primary_niche, rawProfile?.primary_platform, user]);

  return {
    profile,
    rawProfile,
    isLoading: isAuthLoading || isLoading,
    error,
  };
}
