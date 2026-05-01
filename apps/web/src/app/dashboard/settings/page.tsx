"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AuthInput } from "../../../components/auth/auth-input";
import { AuthSelect } from "../../../components/auth/auth-select";
import { useUserContext } from "../../../lib/auth/user-context";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";
import { upsertPublicUserProfile } from "../../../lib/users/profile";
import { useCreatorProfile } from "../../../lib/users/use-creator-profile";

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

export default function SettingsPage() {
  const router = useRouter();
  const { user } = useUserContext();
  const { rawProfile, isLoading: isProfileLoading } = useCreatorProfile();

  const [name, setName] = useState("");
  const [platform, setPlatform] = useState("");
  const [niche, setNiche] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Password change state
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);

  // Hydrate form with existing profile data
  useEffect(() => {
    if (rawProfile) {
      setName(rawProfile.display_name ?? "");
      setPlatform(rawProfile.primary_platform ?? "");
      setNiche(rawProfile.primary_niche ?? "");
    }
  }, [rawProfile]);

  const handleSaveProfile = async () => {
    if (!user) return;

    if (!name.trim()) {
      setErrorMessage("Name is required.");
      return;
    }

    setIsSaving(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const supabase = getSupabaseBrowserClient();
      await upsertPublicUserProfile({
        supabase,
        userId: user.id,
        email: user.email ?? "",
        name: name.trim(),
        platform,
        niche,
        mirrorToAuthMetadata: true,
      });
      setSuccessMessage("Profile updated successfully.");
    } catch (e) {
      setErrorMessage(e instanceof Error ? e.message : "Failed to save profile.");
    } finally {
      setIsSaving(false);
    }
  };

  const handleChangePassword = async () => {
    setPasswordError(null);
    setPasswordSuccess(null);

    if (!newPassword.trim()) {
      setPasswordError("Please enter a new password.");
      return;
    }
    if (newPassword.length < 6) {
      setPasswordError("Password must be at least 6 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordError("Passwords do not match.");
      return;
    }

    setIsChangingPassword(true);
    try {
      const supabase = getSupabaseBrowserClient();
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      if (error) {
        setPasswordError(error.message);
        return;
      }
      setPasswordSuccess("Password updated successfully.");
      setNewPassword("");
      setConfirmPassword("");
    } catch (e) {
      setPasswordError(e instanceof Error ? e.message : "Failed to update password.");
    } finally {
      setIsChangingPassword(false);
    }
  };

  if (isProfileLoading) {
    return (
      <div className="space-y-6">
        <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
          <div className="h-3 w-20 animate-pulse rounded bg-white/10" />
          <div className="mt-4 h-6 w-48 animate-pulse rounded bg-white/10" />
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Profile Settings */}
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Settings</p>
        <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">
          Manage your creator workspace
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          Update your profile, platform preferences, and account security settings.
        </p>
      </section>

      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <h2 className="text-lg font-semibold text-white">Creator Profile</h2>
        <p className="mt-1 text-sm text-slate-400">
          These details personalize your Creator DNA analysis and idea generation.
        </p>

        <div className="mt-6 grid max-w-xl gap-4">
          <div>
            <label htmlFor="settings-name" className="block text-sm font-medium text-slate-200">
              Display Name
            </label>
            <input
              id="settings-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your full name"
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/80 px-4 py-3 text-sm text-white placeholder:text-slate-500 outline-none focus:border-cyan-300/50 transition"
            />
          </div>

          <div>
            <label htmlFor="settings-email" className="block text-sm font-medium text-slate-200">
              Email
            </label>
            <input
              id="settings-email"
              type="email"
              value={user?.email ?? ""}
              disabled
              className="mt-1 w-full rounded-xl border border-white/10 bg-slate-900/50 px-4 py-3 text-sm text-slate-400 cursor-not-allowed"
            />
            <p className="mt-1 text-xs text-slate-500">Email cannot be changed here.</p>
          </div>

          <div>
            <label htmlFor="settings-platform" className="block text-sm font-medium text-slate-200">
              Primary Platform
            </label>
            <select
              id="settings-platform"
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/80 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/50 transition"
            >
              <option value="">Select platform</option>
              {platformOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="settings-niche" className="block text-sm font-medium text-slate-200">
              Primary Niche
            </label>
            <select
              id="settings-niche"
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/80 px-4 py-3 text-sm text-white outline-none focus:border-cyan-300/50 transition"
            >
              <option value="">Select niche</option>
              {nicheOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => void handleSaveProfile()}
              disabled={isSaving}
              className="inline-flex items-center justify-center rounded-xl bg-white px-6 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSaving ? "Saving..." : "Save profile"}
            </button>
          </div>

          {successMessage ? (
            <p className="rounded-xl border border-emerald-300/30 bg-emerald-400/10 px-4 py-2 text-xs text-emerald-100">
              {successMessage}
            </p>
          ) : null}

          {errorMessage ? (
            <p className="rounded-xl border border-rose-300/30 bg-rose-400/10 px-4 py-2 text-xs text-rose-100">
              {errorMessage}
            </p>
          ) : null}
        </div>
      </section>

      {/* Password Change */}
      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
        <h2 className="text-lg font-semibold text-white">Change Password</h2>
        <p className="mt-1 text-sm text-slate-400">
          Update your account password. Must be at least 6 characters.
        </p>

        <div className="mt-6 grid max-w-xl gap-4">
          <div>
            <label htmlFor="new-password" className="block text-sm font-medium text-slate-200">
              New Password
            </label>
            <input
              id="new-password"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Enter new password"
              autoComplete="new-password"
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/80 px-4 py-3 text-sm text-white placeholder:text-slate-500 outline-none focus:border-cyan-300/50 transition"
            />
          </div>

          <div>
            <label htmlFor="confirm-new-password" className="block text-sm font-medium text-slate-200">
              Confirm New Password
            </label>
            <input
              id="confirm-new-password"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm new password"
              autoComplete="new-password"
              className="mt-1 w-full rounded-xl border border-white/15 bg-slate-900/80 px-4 py-3 text-sm text-white placeholder:text-slate-500 outline-none focus:border-cyan-300/50 transition"
            />
          </div>

          <div className="pt-2">
            <button
              type="button"
              onClick={() => void handleChangePassword()}
              disabled={isChangingPassword}
              className="inline-flex items-center justify-center rounded-xl border border-white/15 bg-white/5 px-6 py-3 text-sm font-semibold text-slate-100 transition hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isChangingPassword ? "Updating..." : "Update password"}
            </button>
          </div>

          {passwordSuccess ? (
            <p className="rounded-xl border border-emerald-300/30 bg-emerald-400/10 px-4 py-2 text-xs text-emerald-100">
              {passwordSuccess}
            </p>
          ) : null}

          {passwordError ? (
            <p className="rounded-xl border border-rose-300/30 bg-rose-400/10 px-4 py-2 text-xs text-rose-100">
              {passwordError}
            </p>
          ) : null}
        </div>
      </section>
    </div>
  );
}
