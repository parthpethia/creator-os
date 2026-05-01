import { createServerClient } from "@supabase/ssr";
import { type NextRequest, NextResponse } from "next/server";

import { getRequiredSupabaseEnv } from "../env";

/**
 * Creates a Supabase client scoped to the middleware lifecycle.
 * Automatically refreshes expired auth tokens by proxying cookie
 * reads/writes through the request/response pair.
 */
export function createMiddlewareSupabaseClient(request: NextRequest) {
  const { url, anonKey } = getRequiredSupabaseEnv();
  let response = NextResponse.next({ request });

  const supabase = createServerClient(url, anonKey, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet) {
        for (const { name, value } of cookiesToSet) {
          request.cookies.set(name, value);
        }
        response = NextResponse.next({ request });
        for (const { name, value, options } of cookiesToSet) {
          response.cookies.set(name, value, options);
        }
      },
    },
  });

  return { supabase, response };
}
