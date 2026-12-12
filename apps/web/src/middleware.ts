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
  return pathname === "/auth/login" || pathname === "/auth/signup" || pathname === "/auth/forgot-password";
}

const SUPABASE_AUTH_TIMEOUT_MS = 2500;

function hasSupabaseAuthCookie(request: NextRequest): boolean {
  return request.cookies.getAll().some((cookie) => cookie.name.startsWith("sb-"));
}

async function getUserWithTimeout(
  supabase: NonNullable<ReturnType<typeof createMiddlewareSupabaseClient>["supabase"]>,
) {
  let timeoutId: ReturnType<typeof setTimeout> | undefined;
  try {
    return await Promise.race([
      supabase.auth.getUser(),
      new Promise<never>((_, reject) => {
        timeoutId = setTimeout(
          () => reject(new Error(`Supabase auth.getUser() timed out after ${SUPABASE_AUTH_TIMEOUT_MS}ms`)),
          SUPABASE_AUTH_TIMEOUT_MS,
        );
      }),
    ]);
  } finally {
    if (timeoutId !== undefined) {
      clearTimeout(timeoutId);
    }
  }
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const dashboardRoute = isDashboardRoute(pathname);
  const authRoute = isAuthRoute(pathname);

  // Skip remote auth checks on public routes (e.g. "/", "/dashboard/demo", "/auth/callback")
  // so edge middleware never blocks or times out on public pages.
  if (isPublicRoute(pathname) || (!dashboardRoute && !authRoute)) {
    return NextResponse.next({ request });
  }

  // Fast-path when no Supabase session cookie is present
  if (!hasSupabaseAuthCookie(request)) {
    if (dashboardRoute) {
      const loginUrl = request.nextUrl.clone();
      loginUrl.pathname = "/auth/login";
      loginUrl.searchParams.set("redirect", pathname);
      return NextResponse.redirect(loginUrl);
    }
    return NextResponse.next({ request });
  }

  try {
    const { supabase, getResponse } = createMiddlewareSupabaseClient(request);

    if (!supabase) {
      // If Supabase is unconfigured or unavailable, allow navigation without auth redirects
      return getResponse();
    }

    // Refresh auth session with a bounded timeout so Edge Middleware never hits 504
    const {
      data: { user },
    } = await getUserWithTimeout(supabase);

    // Unauthenticated users trying to access dashboard → redirect to login
    if (!user && dashboardRoute) {
      const loginUrl = request.nextUrl.clone();
      loginUrl.pathname = "/auth/login";
      loginUrl.searchParams.set("redirect", pathname);
      return NextResponse.redirect(loginUrl);
    }

    // Authenticated users trying to access auth pages → redirect to dashboard (or safe redirect target)
    if (user && authRoute) {
      const redirectParam = request.nextUrl.searchParams.get("redirect");
      const safeTarget =
        redirectParam && redirectParam.startsWith("/") && !redirectParam.startsWith("//")
          ? redirectParam
          : "/dashboard";
      const parsedTarget = new URL(safeTarget, "http://localhost");
      const targetUrl = request.nextUrl.clone();
      targetUrl.pathname = parsedTarget.pathname;
      targetUrl.search = parsedTarget.search;
      return NextResponse.redirect(targetUrl);
    }

    return getResponse();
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
