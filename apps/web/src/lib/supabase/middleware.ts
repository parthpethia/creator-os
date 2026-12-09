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

  if (!url || !anonKey || !url.startsWith("http")) {
    return { supabase: null, getResponse: () => response };
  }

  try {
    const supabase = createServerClient(url, anonKey, {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          try {
            for (const { name, value } of cookiesToSet) {
              request.cookies.set(name, value);
            }
            response = NextResponse.next({ request });
            for (const { name, value, options } of cookiesToSet) {
              response.cookies.set(name, value, options);
            }
          } catch {
            // setAll can be ignored if response is already headers-sent
          }
        },
      },
    });

    return { supabase, getResponse: () => response };
  } catch (error) {
    console.warn("Failed to initialize Supabase middleware client:", error);
    return { supabase: null, getResponse: () => response };
  }
}
