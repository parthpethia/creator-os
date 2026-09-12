"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthSelect } from "../../../components/auth/auth-select";
import { AuthShell } from "../../../components/auth/auth-shell";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";
import { upsertPublicUserProfile } from "../../../lib/users/profile";

type OnboardingProfileDraft = {
  name: string;
  platform: string;
  niche: string;
};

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
  const [profileSaveError, setProfileSaveError] = useState<string | null>(null);
  const [pendingDraft, setPendingDraft] = useState<OnboardingProfileDraft | null>(null);
  const [requiresEmailConfirmation, setRequiresEmailConfirmation] = useState(false);
  const [createdEmail, setCreatedEmail] = useState<string | null>(null);

  const handleSignup = async (formData: FormData) => {
    const email = String(formData.get("email") ?? "");
    const password = String(formData.get("password") ?? "");
    const name = String(formData.get("name") ?? "");
    const platform = String(formData.get("platform") ?? "");
    const niche = String(formData.get("niche") ?? "");

    setErrorMessage(null);
    setProfileSaveError(null);
    setRequiresEmailConfirmation(false);
    setIsSubmitting(true);

    if (!email || !password) {
      setIsSubmitting(false);
      setErrorMessage("Email and password are required.");
      return;
    }

    if (!name || !platform || !niche) {
      setIsSubmitting(false);
      setErrorMessage("Please enter your name and select a platform + niche.");
      return;
    }

    const draft = { name, platform, niche } satisfies OnboardingProfileDraft;
    setPendingDraft(draft);

    const supabase = getSupabaseBrowserClient();

    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        data: {
          display_name: name,
          primary_platform: platform,
          primary_niche: niche,
        },
      },
    });

    setIsSubmitting(false);
    if (error) {
      setErrorMessage(error.message);
      return;
    }

    const createdUser = data.user;
    if (!createdUser) {
      setErrorMessage("Signup succeeded, but no user was returned.");
      return;
    }

    if (!data.session) {
      setRequiresEmailConfirmation(true);
      setCreatedEmail(email);
      return;
    }

    try {
      await upsertPublicUserProfile({
        supabase,
        userId: createdUser.id,
        email,
        name,
        platform,
        niche,
        mirrorToAuthMetadata: false,
      });
      // Do not set isSubmitting(false) to maintain loading state during router transition
      router.refresh();
      router.push("/dashboard");
    } catch (e) {
      setIsSubmitting(false);
      const message = e instanceof Error ? e.message : "Failed to save your creator profile.";
      setProfileSaveError(message);
      setCreatedEmail(email);
    }
  };

  const handleRetryProfileSave = async () => {
    if (!pendingDraft || !createdEmail) return;
    setErrorMessage(null);
    setProfileSaveError(null);
    setIsSubmitting(true);

    const supabase = getSupabaseBrowserClient();
    const {
      data: { user },
      error: userError,
    } = await supabase.auth.getUser();

    if (userError || !user) {
      setIsSubmitting(false);
      setProfileSaveError(userError?.message ?? "You are no longer signed in. Please log in and retry.");
      return;
    }

    try {
      await upsertPublicUserProfile({
        supabase,
        userId: user.id,
        email: createdEmail,
        name: pendingDraft.name,
        platform: pendingDraft.platform,
        niche: pendingDraft.niche,
        mirrorToAuthMetadata: true,
      });
      // Do not set isSubmitting(false) to maintain loading state during router transition
      router.refresh();
      router.push("/dashboard");
    } catch (e) {
      setIsSubmitting(false);
      const message = e instanceof Error ? e.message : "Failed to save your creator profile.";
      setProfileSaveError(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleGoogle = async () => {
    setErrorMessage(null);

    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/auth/callback`,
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
            <span className="w-full border-t border-slate-200 dark:border-white/10" />
          </div>
          <div className="relative flex justify-center">
            <span className="bg-white dark:bg-slate-950 px-3 text-xs uppercase tracking-[0.14em] text-slate-500 dark:text-slate-400">or</span>
          </div>
        </div>

        <GoogleButton label="Continue with Google" onClick={() => void handleGoogle()} disabled={isSubmitting} />
      </form>

      {requiresEmailConfirmation ? (
        <p className="mt-4 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-center text-xs text-slate-200">
          Confirm your email to finish signup{createdEmail ? ` (${createdEmail})` : ""}. Once you’re signed in, we’ll
          finalize your creator profile.
        </p>
      ) : null}

      {profileSaveError ? (
        <div className="mt-4 rounded-xl border border-amber-300/30 bg-amber-400/10 px-4 py-3 text-center text-xs text-amber-50">
          <p className="font-medium">Your account was created, but we couldn’t save your creator profile.</p>
          <p className="mt-1 text-amber-100/80">{profileSaveError}</p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:justify-center">
            <button
              type="button"
              onClick={() => void handleRetryProfileSave()}
              disabled={isSubmitting}
              className="rounded-xl border border-white/15 bg-slate-900/80 px-4 py-2 text-xs font-semibold text-slate-100 transition hover:bg-slate-900 disabled:opacity-60"
            >
              {isSubmitting ? "Retrying..." : "Retry saving profile"}
            </button>
            <button
              type="button"
              onClick={() => router.push("/dashboard")}
              className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-semibold text-slate-100 transition hover:bg-white/10"
            >
              Continue to dashboard
            </button>
          </div>
        </div>
      ) : null}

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
