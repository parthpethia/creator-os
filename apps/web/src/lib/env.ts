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

const PRODUCTION_API_BASE_URL = "https://creatoros-web-production.up.railway.app";
const LOCAL_API_BASE_URL = "http://localhost:8000";
const BROKEN_OR_NON_API_HOSTS = new Set([
  "creatoros.pethiya.com",
  "api.creatoros.pethiya.com",
]);

function isLocalHostname(hostname: string): boolean {
  return hostname === "localhost" || hostname === "127.0.0.1";
}

export function normalizeApiBaseUrl(rawUrl?: string | null): string {
  let url = (rawUrl ?? "").trim();
  const browserHostname = isBrowser ? window.location.hostname : "";
  const isLocalBrowser = isBrowser && isLocalHostname(browserHostname);
  const isRemoteBrowser = isBrowser && !isLocalBrowser;
  const shouldRejectLocalhost = isRemoteBrowser || (isProduction && !isBrowser);

  if (!url) {
    if (isRemoteBrowser || isProduction) {
      return PRODUCTION_API_BASE_URL;
    }
    return LOCAL_API_BASE_URL;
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

  // Guard against stale loopback or non-resolving custom-domain env vars in deployed environments.
  try {
    const parsedHost = new URL(url).hostname.toLowerCase();
    if (
      BROKEN_OR_NON_API_HOSTS.has(parsedHost) ||
      (shouldRejectLocalhost && isLocalHostname(parsedHost))
    ) {
      return PRODUCTION_API_BASE_URL;
    }
  } catch {
    if (shouldRejectLocalhost) {
      return PRODUCTION_API_BASE_URL;
    }
  }

  return url;
}

export function getApiBaseUrl(): string {
  const envValue =
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    process.env.NEXT_PUBLIC_API_URL;
  return normalizeApiBaseUrl(envValue);
}
