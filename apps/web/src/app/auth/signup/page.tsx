"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthSelect } from "../../../components/auth/auth-select";
import { AuthShell } from "../../../components/auth/auth-shell";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";

const platformOptions = [
  { value: "youtube", label: "YouTube" },
  { value: "instagram", label: "Instagram" },
  { value: "tiktok", label: "TikTok" },
  { value: "x", label: "X" },
  { value: "linkedin", label: "LinkedIn" },
];

const nicheOptions = [
  { value: "productivity", label: "Productivity" },
  { value: "finance", label: "Finance" },
  { value: "fitness", label: "Fitness" },
  { value: "business", label: "Business" },
  { value: "lifestyle", label: "Lifestyle" },
  { value: "other", label: "Other" },
];

export default function SignupPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSignup = async (formData: FormData) => {
    const email = String(formData.get("email") ?? "");
    const password = String(formData.get("password") ?? "");
    setErrorMessage(null);
    setIsSubmitting(true);
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.signUp({ email, password });
    setIsSubmitting(false);
    if (error) {
      setErrorMessage(error.message);
      return;
    }
    router.push("/dashboard");
  };

  const handleGoogle = async () => {
    setErrorMessage(null);
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/dashboard`,
      },
    });
    if (error) setErrorMessage(error.message);
  };

  return (
    <AuthShell
      eyebrow="CreatorOS Onboarding"
      title="Create your CreatorOS account"
      subtitle="Set up your creator profile in under two minutes and unlock a system that learns how you think and write."
      trustPoints={[
        "Built to amplify your voice, not replace it.",
        "Your strategy stays grounded in your platform and niche.",
        "Minimal setup now, richer creator intelligence over time.",
      ]}
      footerNote="You can update platform and niche preferences anytime in settings."
    >
      <form
        className="mx-auto grid max-w-xl gap-4"
        onSubmit={async (event) => {
          event.preventDefault();
          const formData = new FormData(event.currentTarget);
          await handleSignup(formData);
        }}
      >
        <AuthInput id="name" label="Name" placeholder="Your full name" autoComplete="name" />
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
          placeholder="Create a secure password"
          autoComplete="new-password"
        />
        <AuthSelect id="platform" label="Primary Platform" options={platformOptions} />
        <AuthSelect id="niche" label="Primary Niche" options={nicheOptions} />

        <div className="pt-2">
          <PrimaryButton label={isSubmitting ? "Creating account..." : "Create your account"} disabled={isSubmitting} />
        </div>

        <div className="relative py-2">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-white/10" />
          </div>
          <div className="relative flex justify-center">
            <span className="bg-slate-950 px-3 text-xs uppercase tracking-[0.14em] text-slate-400">or</span>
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
        By creating an account, you agree to the upcoming Terms and Privacy Policy.
      </p>

      <p className="mt-4 text-center text-sm text-slate-400">
        Already have an account?{" "}
        <Link href="/auth/login" className="font-semibold text-slate-200 hover:text-white">
          Login
        </Link>
      </p>
    </AuthShell>
  );
}
