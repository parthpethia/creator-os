"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, Suspense } from "react";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthShell } from "../../../components/auth/auth-shell";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const errorParam = searchParams?.get("error");
    const errorDesc = searchParams?.get("error_description");
    if (errorDesc) {
      setErrorMessage(errorDesc);
    } else if (errorParam === "auth_callback_failed") {
      setErrorMessage("Authentication failed. Please try again.");
    } else if (errorParam) {
      setErrorMessage("Sign-in was cancelled or failed. Please try again.");
    }
  }, [searchParams]);

  const handleLogin = async (formData: FormData) => {
    const email = String(formData.get("email") ?? "").trim();
    const password = String(formData.get("password") ?? "");
    setErrorMessage(null);

    if (!email || !password) {
      setErrorMessage("Email and password are required.");
      return;
    }

    setIsSubmitting(true);
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    
    if (error) {
      setIsSubmitting(false);
      setErrorMessage(error.message);
      return;
    }
    
    // Do not set isSubmitting(false) here to maintain loading state during Next.js router transition
    const redirectParam = searchParams?.get("redirect");
    const target =
      redirectParam && redirectParam.startsWith("/") && !redirectParam.startsWith("//")
        ? redirectParam
        : "/dashboard";
    router.refresh();
    router.push(target);
  };

  const handleGoogle = async () => {
    setErrorMessage(null);
    setIsSubmitting(true);
    const supabase = getSupabaseBrowserClient();
    const redirectParam = searchParams?.get("redirect");
    const nextPath =
      redirectParam && redirectParam.startsWith("/") && !redirectParam.startsWith("//")
        ? redirectParam
        : "/dashboard";
    const callbackUrl = new URL("/auth/callback", window.location.origin);
    callbackUrl.searchParams.set("next", nextPath);

    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: callbackUrl.toString(),
      },
    });
    if (error) {
      setIsSubmitting(false);
      setErrorMessage(error.message);
    }
  };

  return (
    <AuthShell
      eyebrow="CreatorOS Access"
      title="Welcome back"
      subtitle="Sign in to continue with your creator intelligence system and publish with more strategic clarity."
      trustPoints={[
        "Your scripts and profile stay private to your workspace.",
        "Creator DNA preserves your voice across every draft.",
        "Designed for creators building long-term audience trust.",
      ]}
      footerNote="Secure auth and workspace controls are Supabase-ready."
    >
      <form
        className="mx-auto max-w-xl space-y-4"
        onSubmit={async (event) => {
          event.preventDefault();
          const formData = new FormData(event.currentTarget);
          await handleLogin(formData);
        }}
      >
        <AuthInput
          id="email"
          label="Email"
          type="email"
          placeholder="you@creator.com"
          autoComplete="email"
        />
        <AuthInput
          id="password"
          label="Password"
          type="password"
          placeholder="••••••••"
          autoComplete="current-password"
        />

        <div className="flex items-center justify-end">
          <Link href="/auth/forgot-password" className="text-xs text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition">
            Forgot password?
          </Link>
        </div>

        <div className="pt-2">
          <PrimaryButton label={isSubmitting ? "Signing in..." : "Login to CreatorOS"} disabled={isSubmitting} />
        </div>

        <div className="relative py-2">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-slate-200 dark:border-white/10" />
          </div>
          <div className="relative flex justify-center">
            <span className="bg-white dark:bg-slate-950 px-3 text-xs uppercase tracking-[0.14em] text-slate-500 dark:text-slate-400">or</span>
          </div>
        </div>

        <GoogleButton label="Continue with Google" onClick={() => void handleGoogle()} disabled={isSubmitting} />
      </form>

      {errorMessage ? (
        <p className="mt-4 rounded-xl border border-rose-300/30 bg-rose-400/10 px-4 py-2 text-center text-xs text-rose-100">
          {errorMessage}
        </p>
      ) : null}

      <p className="mt-5 text-center text-xs text-slate-500">
        By continuing, you agree to the Terms of Use and acknowledge the Privacy Notice.
      </p>

      <p className="mt-4 text-center text-sm text-slate-400">
        New to CreatorOS?{" "}
        <Link href="/auth/signup" className="font-semibold text-slate-200 hover:text-white">
          Create an account
        </Link>
      </p>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">Loading...</div>}>
      <LoginContent />
    </Suspense>
  );
}
