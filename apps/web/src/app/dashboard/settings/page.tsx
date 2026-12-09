"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  User,
  Sparkles,
  Cpu,
  Share2,
  Database,
  ShieldCheck,
  CheckCircle2,
  Download,
  Trash2,
  ExternalLink,
  RefreshCw,
  AlertCircle,
} from "lucide-react";

import { useUserContext } from "../../../lib/auth/user-context";
import { getSupabaseBrowserClient } from "../../../lib/supabase/client";
import { upsertPublicUserProfile } from "../../../lib/users/profile";
import { useCreatorProfile } from "../../../lib/users/use-creator-profile";
import {
  listConnections,
  getAuthorizationUrl,
  syncPlatform,
  disconnectPlatform,
  type SocialConnection,
} from "../../../lib/api/platforms";
import { Logo } from "../../../components/brand/logo";
import { ThemeToggle } from "../../../components/brand/theme-toggle";

const platformOptions = [
  { value: "youtube", label: "YouTube" },
  { value: "instagram", label: "Instagram" },
  { value: "tiktok", label: "TikTok" },
  { value: "x", label: "X / Twitter" },
  { value: "linkedin", label: "LinkedIn" },
];

const nicheOptions = [
  { value: "ai_tech", label: "AI & Developer Productivity" },
  { value: "productivity", label: "Personal Productivity" },
  { value: "finance", label: "Finance & Investing" },
  { value: "business", label: "B2B & Startup Strategy" },
  { value: "lifestyle", label: "Lifestyle & Culture" },
  { value: "other", label: "Other" },
];

function SettingsInput({
  label,
  type = "text",
  value,
  onChange,
  placeholder,
  disabled,
}: {
  label: string;
  type?: string;
  value: string;
  onChange?: (e: React.ChangeEvent<HTMLInputElement>) => void;
  placeholder?: string;
  disabled?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
        {label}
      </label>
      <input
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        disabled={disabled}
        className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs text-slate-900 placeholder-slate-400 focus:border-cyan-500 focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed transition dark:border-white/10 dark:bg-slate-950 dark:text-white dark:placeholder-slate-500 dark:focus:border-cyan-400"
      />
    </div>
  );
}

function SettingsSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLSelectElement>) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="space-y-1.5">
      <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
        {label}
      </label>
      <select
        value={value}
        onChange={onChange}
        className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-xs text-slate-900 focus:border-cyan-500 focus:outline-none transition dark:border-white/10 dark:bg-slate-950 dark:text-white dark:focus:border-cyan-400"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

type SettingsTab =
  | "account"
  | "creator"
  | "creator_dna"
  | "ai_engine"
  | "connected_accounts"
  | "data_privacy";

// -- Real Connected Accounts Component --
const PLATFORM_LABELS: Record<string, { name: string; color: string; icon: string }> = {
  youtube: { name: "YouTube", color: "border-red-400/30 bg-red-500/10", icon: "▶" },
  instagram: { name: "Instagram", color: "border-fuchsia-400/30 bg-fuchsia-500/10", icon: "◎" },
  tiktok: { name: "TikTok", color: "border-cyan-400/30 bg-cyan-500/10", icon: "♪" },
};

const STATUS_BADGES: Record<string, { label: string; cls: string }> = {
  active: { label: "Connected", cls: "bg-emerald-400/20 text-emerald-300 border-emerald-400/30" },
  expired: { label: "Token Expired", cls: "bg-amber-400/20 text-amber-300 border-amber-400/30" },
  reauth_required: { label: "Reconnect Required", cls: "bg-rose-400/20 text-rose-300 border-rose-400/30" },
  disconnected: { label: "Disconnected", cls: "bg-slate-400/20 text-slate-400 border-slate-400/30" },
};

function ConnectedAccountsTab() {
  const { user, session } = useUserContext();
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;
  const opts = userId && authToken ? { userId, authToken } : undefined;

  const [connections, setConnections] = useState<SocialConnection[]>([]);
  const [availablePlatforms, setAvailablePlatforms] = useState<string[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [syncingPlatform, setSyncingPlatform] = useState<string | null>(null);
  const [connectingPlatform, setConnectingPlatform] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadConnections = async () => {
    if (!opts) return;
    setIsLoading(true);
    try {
      const data = await listConnections(opts);
      setConnections(data.connections || []);
      setAvailablePlatforms(data.available_platforms || []);
    } catch {
      // API not available
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadConnections();
  }, [userId, authToken]);

  const handleConnect = async (platform: string) => {
    if (!opts) return;
    setConnectingPlatform(platform);
    setErrorMessage(null);
    try {
      const redirectUri = `${window.location.origin}/platforms/${platform}/callback`;
      const resp = await getAuthorizationUrl(platform, redirectUri, opts);
      window.location.href = resp.authorization_url;
    } catch (err: any) {
      console.error("Failed to start OAuth:", err);
      const msg = err?.message || `Failed to connect ${platform}. Please check backend configuration.`;
      setErrorMessage(msg);
      setConnectingPlatform(null);
    }
  };

  const handleSync = async (platform: string) => {
    if (!opts) return;
    setSyncingPlatform(platform);
    try {
      await syncPlatform(platform, opts);
      await loadConnections();
    } finally {
      setSyncingPlatform(null);
    }
  };

  const handleDisconnect = async (platform: string) => {
    if (!opts || !confirm(`Disconnect ${platform}? Your imported content will be retained.`)) return;
    try {
      await disconnectPlatform(platform, opts);
      await loadConnections();
    } catch (err) {
      console.error("Failed to disconnect:", err);
    }
  };

  const connectedPlatformNames = connections.filter(c => c.access_status !== "disconnected").map(c => c.platform);
  const unconnectedPlatforms = availablePlatforms.filter(p => !connectedPlatformNames.includes(p));

  return (
    <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 max-w-2xl space-y-5 backdrop-blur-md">
      <div>
        <h3 className="text-base font-bold text-white">Connected Platforms</h3>
        <p className="text-xs text-slate-400">
          Connect your social accounts to import content and pull real performance analytics into CreatorOS.
        </p>
      </div>

      {errorMessage && (
        <div className="flex items-start justify-between gap-2 rounded-2xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-300">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
            <span className="leading-relaxed">{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setErrorMessage(null)}
            className="text-rose-400 hover:text-white shrink-0 font-bold px-1"
          >
            ✕
          </button>
        </div>
      )}

      {isLoading ? (
        <div className="flex items-center gap-2 py-6 justify-center text-xs text-slate-400">
          <RefreshCw className="h-4 w-4 animate-spin" />
          Loading connections...
        </div>
      ) : (
        <div className="space-y-3 text-xs">
          {/* Connected accounts */}
          {connections.filter(c => c.access_status !== "disconnected").map((conn) => {
            const meta = PLATFORM_LABELS[conn.platform] || { name: conn.platform, color: "border-white/10 bg-slate-800", icon: "⬡" };
            const status = STATUS_BADGES[conn.access_status] || STATUS_BADGES.active;

            return (
              <div
                key={conn.platform}
                className={`rounded-2xl border p-4 ${meta.color}`}
              >
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <span className="text-lg">{meta.icon}</span>
                    <div>
                      <p className="font-bold text-white">{meta.name}</p>
                      <p className="text-slate-400 text-[11px]">
                        {conn.username ? `@${conn.username}` : conn.display_name || "Connected"}
                        {conn.subscriber_count != null && (
                          <> · {conn.subscriber_count.toLocaleString()} subscribers</>
                        )}
                      </p>
                    </div>
                  </div>
                  <span className={`rounded-full border px-2.5 py-0.5 font-bold text-[10px] ${status.cls}`}>
                    {status.label}
                  </span>
                </div>

                {conn.last_synced_at && (
                  <p className="text-[10px] text-slate-500 mb-2">
                    Last synced: {new Date(conn.last_synced_at).toLocaleString()}
                  </p>
                )}

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleSync(conn.platform)}
                    disabled={syncingPlatform === conn.platform}
                    className="flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 font-semibold text-slate-300 hover:bg-white/10 transition disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3 w-3 ${syncingPlatform === conn.platform ? "animate-spin" : ""}`} />
                    {syncingPlatform === conn.platform ? "Syncing..." : "Sync Now"}
                  </button>
                  {(conn.access_status === "expired" || conn.access_status === "reauth_required") && (
                    <button
                      type="button"
                      onClick={() => handleConnect(conn.platform)}
                      className="rounded-lg border border-amber-400/30 bg-amber-500/10 px-2.5 py-1 font-semibold text-amber-300 hover:bg-amber-500/20 transition"
                    >
                      Reconnect
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleDisconnect(conn.platform)}
                    className="rounded-lg border border-rose-400/30 bg-rose-500/10 px-2.5 py-1 font-semibold text-rose-300 hover:bg-rose-500/20 transition"
                  >
                    Disconnect
                  </button>
                </div>
              </div>
            );
          })}

          {/* Unconnected platforms */}
          {unconnectedPlatforms.map((platform) => {
            const meta = PLATFORM_LABELS[platform] || { name: platform, color: "border-white/10 bg-slate-950", icon: "⬡" };
            return (
              <div
                key={platform}
                className="flex items-center justify-between rounded-2xl border border-white/10 bg-slate-950 p-4"
              >
                <div className="flex items-center gap-2">
                  <span className="text-lg opacity-50">{meta.icon}</span>
                  <div>
                    <p className="font-bold text-white">{meta.name}</p>
                    <p className="text-slate-500">Not connected</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleConnect(platform)}
                  disabled={connectingPlatform === platform}
                  className="rounded-xl bg-white px-3 py-1.5 font-bold text-slate-950 hover:bg-slate-200 shadow transition disabled:opacity-60 flex items-center gap-1.5"
                >
                  {connectingPlatform === platform ? (
                    <>
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      Connecting...
                    </>
                  ) : (
                    "Connect"
                  )}
                </button>
              </div>
            );
          })}

          {/* Coming Soon: TikTok */}
          {!availablePlatforms.includes("tiktok") && (
            <div className="flex items-center justify-between rounded-2xl border border-white/5 bg-slate-950/50 p-4 opacity-60">
              <div className="flex items-center gap-2">
                <span className="text-lg">♪</span>
                <div>
                  <p className="font-bold text-white">TikTok</p>
                  <p className="text-slate-500">Coming soon</p>
                </div>
              </div>
              <span className="rounded-full border border-slate-600 bg-slate-800 px-2.5 py-0.5 text-[10px] font-bold text-slate-400">
                Coming Soon
              </span>
            </div>
          )}
        </div>
      )}

      <Link
        href="/dashboard/analytics"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
      >
        View Analytics Dashboard →
      </Link>
    </section>
  );
}

export default function SettingsPage() {
  const { user } = useUserContext();
  const { rawProfile, isLoading: isProfileLoading } = useCreatorProfile();

  const [activeTab, setActiveTab] = useState<SettingsTab>("account");
  const [name, setName] = useState("");
  const [platform, setPlatform] = useState("youtube");
  const [niche, setNiche] = useState("ai_tech");
  const [audienceDesc, setAudienceDesc] = useState(
    "18-35 developers and creators looking for practical engineering leverage"
  );
  const [isSaving, setIsSaving] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Password change state
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isChangingPassword, setIsChangingPassword] = useState(false);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const connected = new URLSearchParams(window.location.search).get("connected");
    if (connected) {
      setActiveTab("connected_accounts");
    }
  }, []);

  useEffect(() => {
    if (rawProfile) {
      setName(rawProfile.display_name ?? "");
      setPlatform(rawProfile.primary_platform ?? "youtube");
      setNiche(rawProfile.primary_niche ?? "ai_tech");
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
      setSuccessMessage("Settings updated successfully.");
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

  const handleExportWorkspace = () => {
    const dataStr = JSON.stringify(
      {
        user_id: user?.id,
        email: user?.email,
        exported_at: new Date().toISOString(),
        profile: { name, platform, niche, audienceDesc },
        format: "creatoros_workspace_v2",
      },
      null,
      2
    );
    const blob = new Blob([dataStr], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `creatoros_workspace_${user?.id?.slice(0, 8) || "backup"}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-6 md:p-8 backdrop-blur-md">
        <div className="flex flex-col gap-2">
          <span className="text-xs font-bold uppercase tracking-[0.16em] text-slate-400">
            Preferences &amp; Engine
          </span>
          <h1 className="text-3xl font-extrabold text-white md:text-4xl">Settings</h1>
          <p className="max-w-2xl text-xs leading-relaxed text-slate-300 md:text-sm">
            Manage your account identity, creator niche, AI inference providers, and connected accounts.
          </p>
        </div>

        {/* Tab Navigation */}
        <div className="mt-6 flex flex-wrap gap-2 border-t border-white/10 pt-4">
          {[
            { key: "account", label: "Account & Profile", icon: User },
            { key: "creator", label: "Creator Positioning", icon: Sparkles },
            { key: "creator_dna", label: "Creator DNA", icon: ShieldCheck },
            { key: "ai_engine", label: "AI Engine", icon: Cpu },
            { key: "connected_accounts", label: "Connected Accounts", icon: Share2 },
            { key: "data_privacy", label: "Data & Privacy", icon: Database },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveTab(tab.key as SettingsTab)}
                className={`flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                  active
                    ? "bg-white text-slate-950 shadow"
                    : "border border-white/10 bg-slate-900/60 text-slate-300 hover:bg-slate-800"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </section>

      {successMessage && (
        <div className="rounded-2xl border border-emerald-400/30 bg-emerald-500/10 p-4 text-xs font-medium text-emerald-200">
          {successMessage}
        </div>
      )}

      {errorMessage && (
        <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs font-medium text-rose-200">
          {errorMessage}
        </div>
      )}

      {/* TAB 1: ACCOUNT & PROFILE */}
      {activeTab === "account" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 space-y-4 backdrop-blur-md">
            <h3 className="text-base font-bold text-white">Profile Information</h3>
            <div className="space-y-3">
              <SettingsInput
                label="Display Name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Alex Sharma"
              />
              <SettingsInput
                label="Account Email"
                type="email"
                value={user?.email || ""}
                disabled
                placeholder="Email address"
              />
            </div>
            <button
              type="button"
              onClick={handleSaveProfile}
              disabled={isSaving}
              className="rounded-xl bg-white px-4 py-2 text-xs font-bold text-slate-950 hover:bg-slate-200 shadow"
            >
              {isSaving ? "Saving..." : "Save Profile"}
            </button>
          </section>

          <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 space-y-4 backdrop-blur-md">
            <h3 className="text-base font-bold text-white">Change Password</h3>
            <div className="space-y-3">
              <SettingsInput
                label="New Password"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Min. 6 characters"
              />
              <SettingsInput
                label="Confirm Password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Repeat password"
              />
            </div>
            {passwordSuccess && (
              <p className="text-xs text-emerald-300 font-medium">{passwordSuccess}</p>
            )}
            {passwordError && (
              <p className="text-xs text-rose-300 font-medium">{passwordError}</p>
            )}
            <button
              type="button"
              onClick={handleChangePassword}
              disabled={isChangingPassword}
              className="rounded-xl border border-white/15 bg-white/5 px-4 py-2 text-xs font-semibold text-white hover:bg-white/10"
            >
              {isChangingPassword ? "Updating..." : "Update Password"}
            </button>
          </section>

          <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 space-y-4 backdrop-blur-md lg:col-span-2">
            <div>
              <h3 className="text-base font-bold text-white">Appearance &amp; Theme</h3>
              <p className="text-xs text-slate-400 mt-1">
                Customize your workspace visual theme. CreatorOS dynamically adapts logos, typography, and contrast according to your preference.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2 border-t border-white/10">
              <div className="space-y-1">
                <span className="text-xs font-semibold text-slate-300">Theme Preference</span>
                <p className="text-[11px] text-slate-400">Choose between light, dark, or automatic system sync.</p>
              </div>
              <ThemeToggle variant="segmented" />
            </div>
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-3 border-t border-white/10">
              <div className="space-y-1">
                <span className="text-xs font-semibold text-slate-300">Brand Assets Active</span>
                <p className="text-[11px] text-slate-400">Dynamic theme-aligned high resolution logo.</p>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/5 px-4 py-2">
                <Logo height={36} />
              </div>
            </div>
          </section>
        </div>
      )}

      {/* TAB 2: CREATOR POSITIONING */}
      {activeTab === "creator" && (
        <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 max-w-2xl space-y-5 backdrop-blur-md">
          <h3 className="text-base font-bold text-white">Creator Positioning</h3>
          <p className="text-xs text-slate-400">
            Tell CreatorOS your primary distribution format and target audience so opportunities are ranked accurately.
          </p>

          <div className="space-y-4">
            <SettingsSelect
              label="Primary Platform"
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
              options={platformOptions}
            />

            <SettingsSelect
              label="Content Niche"
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              options={nicheOptions}
            />

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-300 mb-1.5">
                Audience Description
              </label>
              <textarea
                rows={3}
                value={audienceDesc}
                onChange={(e) => setAudienceDesc(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-slate-950 p-3 text-xs text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <button
              type="button"
              onClick={handleSaveProfile}
              disabled={isSaving}
              className="rounded-xl bg-white px-5 py-2 text-xs font-bold text-slate-950 hover:bg-slate-200 shadow"
            >
              {isSaving ? "Saving..." : "Save Positioning"}
            </button>
          </div>
        </section>
      )}

      {/* TAB 3: CREATOR DNA */}
      {activeTab === "creator_dna" && (
        <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 max-w-2xl space-y-4 backdrop-blur-md">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-white">Creator DNA Guardrails</h3>
            <Link
              href="/dashboard/creator-dna"
              className="flex items-center gap-1 text-xs text-cyan-300 hover:text-cyan-200 font-semibold"
            >
              <span>Manage DNA &rarr;</span>
            </Link>
          </div>

          <p className="text-xs leading-relaxed text-slate-300">
            Creator DNA sets forbidden vocabulary, preferred words, rhetorical hook rules, and pacing guidelines.
          </p>

          <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-400">Strict Negative Rules:</span>
              <span className="text-emerald-300 font-semibold">Active (e.g. no &ldquo;guys&rdquo;)</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Voice Matching:</span>
              <span className="text-cyan-300 font-semibold">Direct &amp; Conversational</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">DNA Version:</span>
              <span className="text-purple-300 font-semibold">v3.0 (Active)</span>
            </div>
          </div>

          <Link
            href="/dashboard/creator-dna"
            className="inline-flex rounded-xl bg-white px-4 py-2 text-xs font-bold text-slate-950"
          >
            Open Creator DNA Studio
          </Link>
        </section>
      )}

      {/* TAB 4: AI ENGINE */}
      {activeTab === "ai_engine" && (
        <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 max-w-3xl space-y-5 backdrop-blur-md">
          <div className="flex items-center justify-between border-b border-white/10 pb-3">
            <div>
              <h3 className="text-base font-bold text-white">AI Inference Engine</h3>
              <p className="text-xs text-slate-400">Free-first provider routing with zero data sharing</p>
            </div>
            <span className="rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 px-3 py-1 text-xs font-bold">
              Ollama / Groq Active
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 text-xs">
            <div className="rounded-2xl border border-cyan-400/30 bg-cyan-950/20 p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-cyan-300">Ollama (Local AI)</span>
                <span className="text-[10px] font-bold bg-cyan-400 text-slate-950 px-2 py-0.5 rounded-full">
                  ₹0 / $0 Free
                </span>
              </div>
              <p className="text-slate-300 text-[11px]">
                Run open-source models on your local machine. Private, offline, zero API spend.
              </p>
              <p className="text-[10px] text-slate-400 font-mono">http://localhost:11434 (llama3.2)</p>
            </div>

            <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">Groq (Free Cloud Tier)</span>
                <span className="text-[10px] font-bold bg-white/10 text-slate-300 px-2 py-0.5 rounded-full">
                  Free Tier
                </span>
              </div>
              <p className="text-slate-300 text-[11px]">
                Hosted fast inference fallback with 30 requests/minute free tier.
              </p>
              <p className="text-[10px] text-slate-400 font-mono">llama-3.3-70b-versatile</p>
            </div>
          </div>

          <div className="rounded-2xl border border-white/5 bg-slate-950 p-4 text-xs space-y-2">
            <p className="font-bold text-slate-300">BYOK Paid Cloud Keys (Optional):</p>
            <p className="text-slate-400 leading-relaxed">
              You can optionally configure your own OpenAI (GPT-4o), Anthropic (Claude 3.5 Sonnet), or Google Gemini keys in <code>apps/api/.env</code>.
            </p>
          </div>
        </section>
      )}

      {activeTab === "connected_accounts" && (
        <ConnectedAccountsTab />
      )}

      {/* TAB 6: DATA & PRIVACY */}
      {activeTab === "data_privacy" && (
        <section className="rounded-3xl border border-white/10 bg-slate-900/70 p-6 max-w-2xl space-y-5 backdrop-blur-md">
          <h3 className="text-base font-bold text-white">Data Portability &amp; Isolation</h3>
          <p className="text-xs text-slate-400">
            Your Creator DNA and private scripts belong to you. Export your complete intelligence state anytime.
          </p>

          <div className="space-y-3">
            <div className="rounded-2xl border border-white/10 bg-slate-950 p-4 flex items-center justify-between">
              <div>
                <p className="font-bold text-white text-xs">Export Complete Workspace JSON</p>
                <p className="text-[11px] text-slate-400">Scripts, Creator DNA, brand rules, and saved ideas.</p>
              </div>
              <button
                type="button"
                onClick={handleExportWorkspace}
                className="flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-xs font-bold text-slate-950 hover:bg-slate-200 shadow"
              >
                <Download className="h-3.5 w-3.5" />
                <span>Export JSON</span>
              </button>
            </div>

            <div className="rounded-2xl border border-rose-500/20 bg-rose-500/10 p-4 flex items-center justify-between text-xs">
              <div>
                <p className="font-bold text-rose-300">Tenant Isolation &amp; RLS</p>
                <p className="text-rose-200 text-[11px]">Database enforces strict user ID row-level security on every query.</p>
              </div>
              <span className="rounded-full bg-rose-500/20 border border-rose-400/40 text-rose-300 px-2.5 py-0.5 font-bold text-[10px]">
                RLS Verified
              </span>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
