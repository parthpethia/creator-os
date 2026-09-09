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

export function normalizeApiBaseUrl(rawUrl?: string | null): string {
  let url = (rawUrl ?? "").trim();

  if (!url) {
    if (typeof window !== "undefined") {
      const hostname = window.location.hostname;
      if (
        hostname.endsWith("pethiya.com") ||
        hostname.includes("railway.app") ||
        hostname.includes("vercel.app")
      ) {
        return "https://creatoros-web-production.up.railway.app";
      }
    }
    if (isProduction) {
      return "https://creatoros-web-production.up.railway.app";
    }
    return "http://localhost:8000";
  }

  // If protocol scheme is missing (e.g. "creatoros-web-production.up.railway.app"),
  // browser fetch() treats it as a relative URL on current origin unless prefixed.
  if (!/^https?:\/\//i.test(url)) {
    if (url.startsWith("localhost") || url.startsWith("127.0.0.1")) {
      url = `http://${url}`;
    } else {
      url = `https://${url}`;
    }
  }

  // Remove trailing slashes
  url = url.replace(/\/+$/, "");

  // If the user configured base URL with /api/v1, strip it to prevent duplicate path segments
  url = url.replace(/\/api\/v1\/?$/i, "");

  return url;
}

export function getApiBaseUrl(): string {
  const envValue =
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    process.env.NEXT_PUBLIC_API_URL;
  return normalizeApiBaseUrl(envValue);
}
