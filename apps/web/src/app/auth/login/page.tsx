import Link from "next/link";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthShell } from "../../../components/auth/auth-shell";

export default function LoginPage() {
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
      <form className="mx-auto max-w-xl space-y-4">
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

        <div className="pt-2">
          <PrimaryButton label="Login to CreatorOS" />
        </div>

        <div className="relative py-2">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-white/10" />
          </div>
          <div className="relative flex justify-center">
            <span className="bg-slate-950 px-3 text-xs uppercase tracking-[0.14em] text-slate-400">or</span>
          </div>
        </div>

        <GoogleButton label="Continue with Google" />
      </form>

      <p className="mt-5 text-center text-xs text-slate-500">
        By continuing, you agree to the upcoming Terms and Privacy Policy.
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
