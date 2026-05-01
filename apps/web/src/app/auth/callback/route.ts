import { NextResponse } from "next/server";

import { getSupabaseServerClient } from "../../../lib/supabase/server";

/**
 * Handles the OAuth callback from Supabase (Google sign-in) and
 * email confirmation redirects. Exchanges the auth code for a session
 * and redirects the user to the dashboard.
 */
export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");
  const next = searchParams.get("next") ?? "/dashboard";

  if (code) {
    const supabase = await getSupabaseServerClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) {
      return NextResponse.redirect(`${origin}${next}`);
    }
  }

  // If no code or exchange failed, redirect to login with an error hint.
  return NextResponse.redirect(`${origin}/auth/login?error=auth_callback_failed`);
}
