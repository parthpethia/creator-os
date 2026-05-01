import type { SupabaseClient } from "@supabase/supabase-js";

export type PublicUserProfile = {
  id: string;
  email: string | null;
  display_name: string | null;
  primary_platform: string | null;
  primary_niche: string | null;
};

const PLATFORM_LABELS: Record<string, string> = {
  youtube: "YouTube",
  instagram: "Instagram",
  tiktok: "TikTok",
  x: "X",
  linkedin: "LinkedIn",
};

const NICHE_LABELS: Record<string, string> = {
  productivity: "Productivity",
  finance: "Finance",
  fitness: "Fitness",
  business: "Business",
  lifestyle: "Lifestyle",
  other: "Other",
};

function toTitleCase(value: string): string {
  return value
    .trim()
    .split(/[\s_-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
    .join(" ");
}

export function formatPlatformLabel(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const normalized = raw.trim().toLowerCase();
  return PLATFORM_LABELS[normalized] ?? toTitleCase(normalized);
}

export function formatNicheLabel(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const normalized = raw.trim().toLowerCase();
  return NICHE_LABELS[normalized] ?? toTitleCase(normalized);
}

export async function getPublicUserProfile(
  supabase: SupabaseClient,
  userId: string,
): Promise<PublicUserProfile | null> {
  const { data, error } = await supabase
    .from("users")
    .select("id,email,display_name,primary_platform,primary_niche")
    .eq("id", userId)
    .maybeSingle();

  if (error) {
    throw new Error(error.message);
  }

  if (!data) return null;
  return data as PublicUserProfile;
}

export type PersistUserProfileInput = {
  supabase: SupabaseClient;
  userId: string;
  email: string;
  name: string;
  platform: string;
  niche: string;
  mirrorToAuthMetadata?: boolean;
};

export type PersistUserProfileResult = {
  profileSaved: boolean;
  metadataSaved: boolean;
  metadataError?: string;
};

export async function upsertPublicUserProfile(input: PersistUserProfileInput): Promise<PersistUserProfileResult> {
  const {
    supabase,
    userId,
    email,
    name,
    platform,
    niche,
    mirrorToAuthMetadata = true,
  } = input;

  const { error: profileError } = await supabase
    .from("users")
    .upsert(
      {
        id: userId,
        email,
        display_name: name,
        primary_platform: platform,
        primary_niche: niche,
      },
      { onConflict: "id" },
    );

  if (profileError) {
    throw new Error(profileError.message);
  }

  if (!mirrorToAuthMetadata) {
    return { profileSaved: true, metadataSaved: false };
  }

  const { error: metadataError } = await supabase.auth.updateUser({
    data: {
      display_name: name,
      primary_platform: platform,
      primary_niche: niche,
    },
  });

  if (metadataError) {
    return { profileSaved: true, metadataSaved: false, metadataError: metadataError.message };
  }

  return { profileSaved: true, metadataSaved: true };
}
