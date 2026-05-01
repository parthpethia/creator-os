"use client";

import Link from "next/link";
import { useState } from "react";

import { PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthShell } from "../../../components/auth/auth-shell";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";

export default function ForgotPasswordPage() {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSubmit = async (formData: FormData) => {
    const email = String(formData.get("email") ?? "");
    setErrorMessage(null);
    setSuccessMessage(null);

    if (!email.trim()) {
      setErrorMessage("Please enter your email address.");
      return;
    }

    setIsSubmitting(true);
    const supabase = getSupabaseBrowserClient();
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/auth/reset-password`,
    });
    setIsSubmitting(false);

    if (error) {
      setErrorMessage(error.message);
      return;
    }

    setSuccessMessage(`Password reset link sent to ${email}. Check your inbox.`);
  };

  return (
    <AuthShell
      eyebrow="CreatorOS Account Recovery"
      title="Reset your password"
      subtitle="Enter your email and we'll send you a link to reset your password."
      trustPoints={[
        "Password reset links expire after 24 hours.",
        "Your scripts, DNA profile, and ideas are never affected.",
        "Contact support if you no longer have access to your email.",
      ]}
      footerNote="Secure password recovery powered by Supabase Auth."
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
          id="email"
          label="Email"
          type="email"
          placeholder="you@creator.com"
          autoComplete="email"
        />

        <div className="pt-2">
          <PrimaryButton
            label={isSubmitting ? "Sending reset link..." : "Send reset link"}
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
        Remember your password?{" "}
        <Link href="/auth/login" className="font-semibold text-slate-200 hover:text-white">
          Back to login
        </Link>
      </p>
    </AuthShell>
  );
}
