const isProduction = process.env.NODE_ENV === "production";
const isBrowser = typeof window !== "undefined";

function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value || !value.trim()) {
    throw new Error(`Missing required environment variable: ${name}`);
  }
  return value;
}

export function getRequiredSupabaseEnv() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    if (isProduction && isBrowser) {
      throw new Error(
        "Missing Supabase env vars in production. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.",
      );
    }
    return { url: url ?? "", anonKey: anonKey ?? "" };
  }

  return { url, anonKey };
}

export function getApiBaseUrl(): string {
  const envValue = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (envValue && envValue.trim()) return envValue;
  if (isProduction && isBrowser) {
    return requireEnv("NEXT_PUBLIC_API_BASE_URL");
  }
  return "http://localhost:8000";
}
