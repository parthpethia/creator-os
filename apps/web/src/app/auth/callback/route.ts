import type { EmailOtpType } from "@supabase/supabase-js";
import { NextResponse } from "next/server";

import { getSupabaseServerClient } from "../../../lib/supabase/server";

function getSafeNextPath(rawNext: string | null): string {
  if (!rawNext || !rawNext.startsWith("/") || rawNext.startsWith("//")) {
    return "/dashboard";
  }
  return rawNext;
}

function getRequestOrigin(request: Request, fallbackOrigin: string): string {
  const forwardedHost = request.headers.get("x-forwarded-host")?.split(",")[0]?.trim();
  const forwardedProto = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim() || "https";
  if (forwardedHost && process.env.NODE_ENV !== "development") {
    return `${forwardedProto}://${forwardedHost}`;
  }
  return fallbackOrigin;
}

/**
 * Handles the OAuth callback from Supabase (Google sign-in) and
 * email confirmation / OTP redirects. Exchanges the auth code for a session
 * and redirects the user to the target route.
 */
export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const redirectOrigin = getRequestOrigin(request, origin);
  const code = searchParams.get("code");
  const tokenHash = searchParams.get("token_hash");
  const type = searchParams.get("type") as EmailOtpType | null;
  const oauthError = searchParams.get("error");
  const oauthErrorDescription = searchParams.get("error_description");
  const next = getSafeNextPath(searchParams.get("next"));

  if (oauthError) {
    const params = new URLSearchParams({ error: oauthError });
    if (oauthErrorDescription) {
      params.set("error_description", oauthErrorDescription);
    }
    return NextResponse.redirect(`${redirectOrigin}/auth/login?${params.toString()}`);
  }

  const supabase = await getSupabaseServerClient();

  if (code) {
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) {
      return NextResponse.redirect(`${redirectOrigin}${next}`);
    }
    console.error("Supabase exchangeCodeForSession failed:", error.message);
  } else if (tokenHash && type) {
    const { error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
    if (!error) {
      return NextResponse.redirect(`${redirectOrigin}${next}`);
    }
    console.error("Supabase verifyOtp failed:", error.message);
  }

  // If no code/token_hash or exchange failed, redirect to login with an error hint.
  return NextResponse.redirect(`${redirectOrigin}/auth/login?error=auth_callback_failed`);
}
