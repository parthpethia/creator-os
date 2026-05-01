"use client";

const CONTINUITY_PREFIX = "creatoros";

export type ContinuityKey =
  | "upload-ui-state"
  | "upload-onboarding"
  | "dna-ready"
  | "dna-profile"
  | "generated-ideas"
  | "selected-idea"
  | "generated-script";

function isBrowser(): boolean {
  return typeof window !== "undefined";
}

export function continuityKey(userId: string, key: ContinuityKey): string {
  return `${CONTINUITY_PREFIX}:${userId}:${key}`;
}

export function getContinuityString(userId: string, key: ContinuityKey): string | null {
  if (!isBrowser()) return null;
  try {
    return window.localStorage.getItem(continuityKey(userId, key));
  } catch {
    return null;
  }
}

export function setContinuityString(userId: string, key: ContinuityKey, value: string): void {
  if (!isBrowser()) return;
  try {
    window.localStorage.setItem(continuityKey(userId, key), value);
  } catch {
    // ignore (storage unavailable)
  }
}

export function removeContinuityKey(userId: string, key: ContinuityKey): void {
  if (!isBrowser()) return;
  try {
    window.localStorage.removeItem(continuityKey(userId, key));
  } catch {
    // ignore
  }
}

export function getContinuityJson<T>(userId: string, key: ContinuityKey): T | null {
  const raw = getContinuityString(userId, key);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function setContinuityJson(userId: string, key: ContinuityKey, value: unknown): void {
  setContinuityString(userId, key, JSON.stringify(value));
}

export function clearContinuityForUser(userId: string): void {
  if (!isBrowser()) return;

  const prefix = `${CONTINUITY_PREFIX}:${userId}:`;
  try {
    const keys = Object.keys(window.localStorage);
    for (const storageKey of keys) {
      if (storageKey.startsWith(prefix)) {
        window.localStorage.removeItem(storageKey);
      }
    }
  } catch {
    // ignore
  }
}

// Removes pre-user-scoped continuity keys from earlier MVP versions.
// Safe to call on logout to prevent accidental stale reads.
export function clearLegacyContinuityKeys(): void {
  if (!isBrowser()) return;

  const legacyKeys: string[] = [
    "creatoros-upload-ui-state",
    "creatoros-upload-onboarding",
    "creatoros-dna-ready",
    "creatoros-dna-profile",
    "creatoros-generated-ideas",
    "creatoros-selected-idea",
    "creatoros-generated-script",
  ];

  try {
    for (const legacyKey of legacyKeys) {
      window.localStorage.removeItem(legacyKey);
    }
  } catch {
    // ignore
  }
}
