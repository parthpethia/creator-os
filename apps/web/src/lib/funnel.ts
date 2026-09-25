"use client";

export const funnelEvents = [
  "homepage_cta_clicked",
  "preview_started",
  "preview_completed",
  "signup_started",
  "signup_completed",
  "first_content_added",
  "first_script_produced",
  "return_visit",
] as const;

export type FunnelEvent = (typeof funnelEvents)[number];

type FunnelContext = {
  surface?: "homepage" | "preview" | "signup" | "onboarding" | "dashboard";
  method?: "email" | "google" | "sample";
};

/**
 * Records product-funnel events without sending content, credentials, or account details.
 * Events are intentionally small and inspectable in deployment logs.
 */
export function trackFunnelEvent(event: FunnelEvent, context: FunnelContext = {}) {
  if (typeof window === "undefined") return;

  const payload = JSON.stringify({ event, context });
  window.dispatchEvent(new CustomEvent("creatoros:funnel", { detail: { event, context } }));

  try {
    if (navigator.sendBeacon) {
      navigator.sendBeacon("/api/funnel", new Blob([payload], { type: "application/json" }));
      return;
    }
    void fetch("/api/funnel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload,
      keepalive: true,
    });
  } catch {
    // Funnel measurement must never block a creator action.
  }
}
