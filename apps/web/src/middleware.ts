import { type NextRequest, NextResponse } from "next/server";

import { createMiddlewareSupabaseClient } from "./lib/supabase/middleware";

const PUBLIC_ROUTES = [
  "/",
  "/auth/login",
  "/auth/signup",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/auth/callback",
  "/dashboard/demo",
];

function isPublicRoute(pathname: string): boolean {
  return PUBLIC_ROUTES.includes(pathname);
}

function isDashboardRoute(pathname: string): boolean {
  return pathname.startsWith("/dashboard") && pathname !== "/dashboard/demo";
}

function isAuthRoute(pathname: string): boolean {
  return pathname.startsWith("/auth/") && pathname !== "/auth/callback";
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  try {
    const { supabase, response } = createMiddlewareSupabaseClient(request);

    if (!supabase) {
      // If Supabase is unconfigured or unavailable, allow navigation without auth redirects
      return response;
    }

    // Refresh auth session
    const {
      data: { user },
    } = await supabase.auth.getUser();

    // Unauthenticated users trying to access dashboard → redirect to login
    if (!user && isDashboardRoute(pathname)) {
      const loginUrl = request.nextUrl.clone();
      loginUrl.pathname = "/auth/login";
      loginUrl.searchParams.set("redirect", pathname);
      return NextResponse.redirect(loginUrl);
    }

    // Authenticated users trying to access auth pages → redirect to dashboard
    if (user && isAuthRoute(pathname)) {
      const dashboardUrl = request.nextUrl.clone();
      dashboardUrl.pathname = "/dashboard";
      return NextResponse.redirect(dashboardUrl);
    }

    return response;
  } catch (error) {
    console.error("Routing Middleware invocation error (bypassing auth check):", error);
    return NextResponse.next({ request });
  }
}

export const config = {
  matcher: [
    // Match all routes except static files, images, and Next.js internals
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
