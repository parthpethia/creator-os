"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight } from "lucide-react";

import { AuthInput } from "../../components/auth/auth-input";
import { AuthSelect } from "../../components/auth/auth-select";
import { AuthShell } from "../../components/auth/auth-shell";
import { ProtectedRoute } from "../../components/auth/protected-route";
import { trackFunnelEvent } from "../../lib/funnel";
import { getSupabaseBrowserClient } from "../../lib/supabase/client";
import { useUserContext } from "../../lib/auth/user-context";
import { upsertPublicUserProfile } from "../../lib/users/profile";

const platforms = [{ value: "youtube", label: "YouTube" }, { value: "instagram", label: "Instagram" }, { value: "tiktok", label: "TikTok" }, { value: "linkedin", label: "LinkedIn" }, { value: "other", label: "Another platform" }];
const niches = [{ value: "productivity", label: "Productivity" }, { value: "business", label: "Business" }, { value: "finance", label: "Finance" }, { value: "fitness", label: "Fitness" }, { value: "lifestyle", label: "Lifestyle" }, { value: "other", label: "Another niche" }];

function OnboardingForm() {
  const router = useRouter();
  const { user } = useUserContext();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (data: FormData) => {
    if (!user?.email) return;
    setIsSubmitting(true); setError(null);
    try {
      await upsertPublicUserProfile({ supabase: getSupabaseBrowserClient(), userId: user.id, email: user.email, name: String(data.get("name") || "Creator"), platform: String(data.get("platform") || "other"), niche: String(data.get("niche") || "other") });
      trackFunnelEvent("signup_completed", { surface: "onboarding" });
      router.push("/dashboard/upload-scripts");
    } catch (e) { setError(e instanceof Error ? e.message : "We could not save your setup."); }
    finally { setIsSubmitting(false); }
  };
  return <AuthShell eyebrow="A minute to tailor your workspace" title="What do you make?" subtitle="These preferences help organize the workspace. They are not used to invent recommendations; add past content before CreatorOS draws conclusions."><form className="grid gap-4" onSubmit={(event) => { event.preventDefault(); void submit(new FormData(event.currentTarget)); }}><AuthInput id="name" label="What should we call you?" placeholder="Your name" autoComplete="name" /><AuthSelect id="platform" label="Where do you publish most?" options={platforms} /><AuthSelect id="niche" label="What is your main topic?" options={niches} /><button disabled={isSubmitting} className="focus-ring mt-2 inline-flex items-center justify-center gap-2 rounded-xl bg-cyan-400 px-4 py-3 text-sm font-bold text-slate-950 disabled:opacity-60">{isSubmitting ? "Saving your setup..." : "Add my first content"}<ArrowRight className="h-4 w-4" /></button></form>{error ? <p className="mt-4 text-sm text-rose-400">{error}</p> : null}</AuthShell>;
}

export default function OnboardingPage() { return <ProtectedRoute><OnboardingForm /></ProtectedRoute>; }
