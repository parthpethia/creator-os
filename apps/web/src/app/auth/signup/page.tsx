"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthShell } from "../../../components/auth/auth-shell";
import { trackFunnelEvent } from "../../../lib/funnel";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";

export default function SignupPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [requiresEmailConfirmation, setRequiresEmailConfirmation] = useState(false);
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);

  const handleSignup = async (formData: FormData) => {
    const email = String(formData.get("email") ?? "");
    const password = String(formData.get("password") ?? "");
    setErrorMessage(null);
    setRequiresEmailConfirmation(false);
    if (!email || !password) {
      setErrorMessage("Email and password are required.");
      return;
    }
    setIsSubmitting(true);
    trackFunnelEvent("signup_started", { surface: "signup", method: "email" });
    const supabase = getSupabaseBrowserClient();
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        emailRedirectTo: `${window.location.origin}/auth/callback?next=/onboarding`,
      },
    });
    setIsSubmitting(false);
    if (error) {
      setErrorMessage(error.message);
      return;
    }
    if (!data.user) {
      setErrorMessage("Signup succeeded, but no account was returned.");
      return;
    }
    if (!data.session) {
      setRequiresEmailConfirmation(true);
      setCreatedEmail(email);
      return;
    }
    trackFunnelEvent("signup_completed", { surface: "signup", method: "email" });
    router.push("/onboarding");
  };

  const handleGoogle = async () => {
    setErrorMessage(null);
    setIsSubmitting(true);
    trackFunnelEvent("signup_started", { surface: "signup", method: "google" });
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: window.location.origin + "/auth/callback?next=/onboarding" },
    });
    if (error) {
      setIsSubmitting(false);
      setErrorMessage(error.message);
    }
  };

  return (
    <AuthShell
      eyebrow="Create your workspace"
      title="Start with an account. Shape your workflow next."
      subtitle="Only your email and password are needed now. Your platform and niche come next, when they can actually improve the experience."
      trustPoints={["Review every AI-assisted draft before you publish.", "Choose your content preferences in the next step.", "Read how workspace and AI-provider data is handled."]}
      footerNote="No creator performance claims are shown until your workspace has enough evidence."
    >
      <form className="mx-auto grid max-w-xl gap-4" onSubmit={async (event) => { event.preventDefault(); await handleSignup(new FormData(event.currentTarget)); }}>
        <AuthInput id="email" label="Email" type="email" placeholder="you@creator.com" autoComplete="email" />
        <AuthInput id="password" label="Password" type="password" placeholder="Create a secure password" autoComplete="new-password" />
        <div className="pt-2"><PrimaryButton label={isSubmitting ? "Creating account..." : "Create your account"} disabled={isSubmitting} /></div>
        <div className="relative py-2"><div className="absolute inset-0 flex items-center"><span className="w-full border-t border-slate-200 dark:border-white/10" /></div><div className="relative flex justify-center"><span className="bg-white px-3 text-xs uppercase tracking-[0.14em] text-slate-500 dark:bg-slate-950 dark:text-slate-400">or</span></div></div>
        <GoogleButton label="Continue with Google" onClick={() => void handleGoogle()} disabled={isSubmitting} />
      </form>
      {requiresEmailConfirmation ? <p className="mt-4 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-center text-xs text-slate-200">Confirm your email to finish signup{createdEmail ? " (" + createdEmail + ")" : ""}. Then return to sign in and complete your creator setup.</p> : null}
      {errorMessage ? <p className="mt-4 rounded-xl border border-rose-300/30 bg-rose-400/10 px-4 py-2 text-center text-xs text-rose-100">{errorMessage}</p> : null}
      <p className="mt-5 text-center text-xs leading-relaxed text-slate-500">By creating an account, you agree to the <Link href="/terms" className="font-semibold text-slate-700 underline dark:text-slate-200">Terms of Use</Link> and acknowledge the <Link href="/privacy" className="font-semibold text-slate-700 underline dark:text-slate-200">Privacy Notice</Link>.</p>
      <p className="mt-4 text-center text-sm text-slate-400">Already have an account? <Link href="/auth/login" className="font-semibold text-slate-200 hover:text-white">Log in</Link></p>
    </AuthShell>
  );
}
