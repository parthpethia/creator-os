import Link from "next/link";

import { GoogleButton, PrimaryButton } from "../../../components/auth/auth-buttons";
import { AuthInput } from "../../../components/auth/auth-input";
import { AuthSelect } from "../../../components/auth/auth-select";
import { AuthShell } from "../../../components/auth/auth-shell";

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
      <form className="mx-auto grid max-w-xl gap-4">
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
          <PrimaryButton label="Create your account" />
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
