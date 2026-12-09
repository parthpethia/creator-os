"use client";

import React, { useEffect, useRef, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { exchangeOAuthCallback } from "@/lib/api/platforms";
import { useUserContext } from "@/lib/auth/user-context";
import { CheckCircle2, AlertCircle, Loader2, ArrowRight } from "lucide-react";
import Link from "next/link";

export default function PlatformOAuthCallbackPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { user, session, isLoading: isAuthLoading } = useUserContext();
  const exchangedRef = useRef(false);

  const platform = (params?.platform as string) || "instagram";
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const errorParam = searchParams.get("error");
  const errorDescription = searchParams.get("error_description");

  const [status, setStatus] = useState<"processing" | "success" | "error">("processing");
  const [statusMessage, setStatusMessage] = useState<string>(
    `Connecting your ${platform === "instagram" ? "Instagram Professional" : platform} account...`
  );
  const [accountDetails, setAccountDetails] = useState<{
    username?: string;
    display_name?: string;
  } | null>(null);

  useEffect(() => {
    let isMounted = true;

    async function handleExchange() {
      if (errorParam) {
        setStatus("error");
        setStatusMessage(
          errorDescription || `Authorization was cancelled or denied by ${platform}.`
        );
        return;
      }

      if (!code || !state) {
        setStatus("error");
        setStatusMessage("Missing authorization code or state token in callback URL.");
        return;
      }

      if (isAuthLoading) {
        return;
      }

      if (!user?.id || !session?.access_token) {
        setStatus("error");
        setStatusMessage("Your CreatorOS session expired. Please sign in again and reconnect your account.");
        return;
      }

      if (exchangedRef.current) {
        return;
      }
      exchangedRef.current = true;

      try {
        setStatusMessage("Verifying secure token and connecting your account...");
        const redirectUri = window.location.origin + window.location.pathname;

        const result = await exchangeOAuthCallback(
          platform,
          {
            code,
            state,
            redirect_uri: redirectUri,
          },
          {
            userId: user.id,
            authToken: session.access_token,
          }
        );

        if (!isMounted) return;

        setStatus("success");
        setAccountDetails({
          username: result.username,
          display_name: result.display_name,
        });
        setStatusMessage(
          `Connected @${result.username || result.display_name || "account"} successfully! Ingesting content library...`
        );

        // Auto-redirect to dashboard settings after brief confirmation
        setTimeout(() => {
          if (isMounted) {
            router.push(`/dashboard/settings?connected=${platform}`);
          }
        }, 2500);
      } catch (err: any) {
        if (!isMounted) return;
        setStatus("error");
        const errMsg =
          err?.response?.data?.detail ||
          err?.message ||
          "Failed to complete OAuth exchange. Please check your credentials and try again.";
        setStatusMessage(errMsg);
      }
    }

    handleExchange();

    return () => {
      isMounted = false;
    };
  }, [code, state, errorParam, errorDescription, platform, router, isAuthLoading, user?.id, session?.access_token]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 px-4 text-slate-100">
      <div className="w-full max-w-md p-8 rounded-2xl bg-slate-900/80 border border-slate-800 shadow-2xl backdrop-blur-xl text-center">
        {status === "processing" && (
          <div className="space-y-5">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-400 animate-pulse">
              <Loader2 className="w-8 h-8 animate-spin" />
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-white">
              Connecting {platform === "instagram" ? "Instagram" : platform}
            </h2>
            <p className="text-sm text-slate-400">{statusMessage}</p>
            <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
              <div className="h-full bg-indigo-500 rounded-full animate-pulse w-3/4" />
            </div>
          </div>
        )}

        {status === "success" && (
          <div className="space-y-5">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
              <CheckCircle2 className="w-8 h-8" />
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-white">
              Account Connected!
            </h2>
            <p className="text-sm text-slate-300">{statusMessage}</p>
            {accountDetails?.username && (
              <div className="inline-block px-3 py-1 rounded-full bg-slate-800 text-xs text-indigo-400 font-mono">
                @{accountDetails.username}
              </div>
            )}
            <div className="pt-2">
              <Link
                href="/dashboard/settings"
                className="inline-flex items-center gap-2 text-sm text-indigo-400 hover:text-indigo-300 transition-colors"
              >
                Go to Connected Accounts <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>
        )}

        {status === "error" && (
          <div className="space-y-5">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-rose-500/10 border border-rose-500/20 flex items-center justify-center text-rose-400">
              <AlertCircle className="w-8 h-8" />
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-white">
              Connection Failed
            </h2>
            <p className="text-sm text-rose-300/90 leading-relaxed">{statusMessage}</p>
            <div className="pt-4 flex flex-col gap-2">
              <Link
                href="/dashboard/settings"
                className="w-full py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 text-sm font-medium transition-colors"
              >
                Return to Settings
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
