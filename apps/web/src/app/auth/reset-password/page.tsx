"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthShell } from "../../../components/auth/auth-shell";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSubmit = async (formData: FormData) => {
    const password = String(formData.get("password") ?? "");
    const confirmPassword = String(formData.get("confirm-password") ?? "");
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!password.trim()) {
      setErrorMessage("Please enter a new password.");
      return;
    }

    if (password.length < 6) {
      setErrorMessage("Password must be at least 6 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.updateUser({ password });
    setIsSubmitting(false);

    if (error) {
      setErrorMessage(error.message);
      return;
    }

    setSuccessMessage("Password updated successfully. Redirecting to dashboard...");
    setTimeout(() => router.push("/dashboard"), 2000);
  };

  return (
    <AuthShell
      eyebrow="CreatorOS Account Recovery"
      title="Set your new password"
      subtitle="Choose a strong password to secure your CreatorOS workspace."
      trustPoints={[
        "Use at least 6 characters with a mix of letters and numbers.",
        "Your creator data remains untouched during password changes.",
        "You'll be redirected to your dashboard after updating.",
      ]}
      footerNote="Secure password update powered by Supabase Auth."
    >
      <form
        className="mx-auto max-w-xl space-y-4"
        onSubmit={async (event) => {
          event.preventDefault();
          const formData = new FormData(event.currentTarget);
          await handleSubmit(formData);
        }}
      >
        <AuthInput
          id="password"
          label="New Password"
          type="password"
          placeholder="Enter new password"
          autoComplete="new-password"
        />
        <AuthInput
          id="confirm-password"
          label="Confirm Password"
          type="password"
          placeholder="Confirm new password"
          autoComplete="new-password"
        />

        <div className="pt-2">
          <PrimaryButton
            label={isSubmitting ? "Updating password..." : "Update password"}
            disabled={isSubmitting}
          />
        </div>
      </form>

      {successMessage ? (
        <p className="mt-4 rounded-xl border border-emerald-300/30 bg-emerald-400/10 px-4 py-2 text-center text-xs text-emerald-100">
          {successMessage}
        </p>
      ) : null}

      {errorMessage ? (
        <p className="mt-4 rounded-xl border border-rose-300/30 bg-rose-400/10 px-4 py-2 text-center text-xs text-rose-100">
          {errorMessage}
        </p>
      ) : null}

      <p className="mt-5 text-center text-sm text-slate-400">
        Need help?{" "}
        <Link href="/auth/login" className="font-semibold text-slate-200 hover:text-white">
          Back to login
        </Link>
      </p>
    </AuthShell>
  );
}
