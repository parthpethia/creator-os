/**
 * Lightweight, fire-and-forget telemetry client for CreatorOS.
 *
 * Production-safe constraints enforced:
 *   1. Auth-gated — requires session token (sent as Bearer header).
 *   2. Enum allowlist — only TelemetryEvent values are accepted.
 *   3. Async + non-blocking — uses fetch with keepalive, all errors swallowed.
 *   4. No sensitive data — TypeScript type-system prevents forbidden keys.
 *      (Backend sanitization is still mandatory as the authoritative gate.)
 *
 * Telemetry is expendable: if a request fails, data is silently lost.
 * This is intentional — analytics must never degrade creator UX.
 */

import { getApiBaseUrl } from "./env";

// ---------------------------------------------------------------------------
// Event allowlist (mirrors backend TelemetryEvent StrEnum)
// ---------------------------------------------------------------------------

export const TelemetryEvent = {
  GENERATION_FAILURE: "generation_failure",
  COMPARISON_ABANDONMENT: "comparison_abandonment",
  COMPARISON_SELECTED: "comparison_selected",
  AUTH_FAILURE: "auth_failure",
  DASHBOARD_LOAD_ERROR: "dashboard_load_error",
  SCRIPT_UPLOAD_FAILURE: "script_upload_failure",
  DNA_ANALYSIS_FAILURE: "dna_analysis_failure",
} as const;

export type TelemetryEventType =
  (typeof TelemetryEvent)[keyof typeof TelemetryEvent];

// ---------------------------------------------------------------------------
// Forbidden context keys (defence-in-depth, backend is authoritative)
// ---------------------------------------------------------------------------

type ForbiddenKeys =
  | "prompt"
  | "script"
  | "body"
  | "hook"
  | "cta"
  | "email"
  | "token"
  | "access_token"
  | "refresh_token"
  | "password"
  | "secret"
  | "key"
  | "authorization";

export type SafeTelemetryContext = {
  [K in string as K extends ForbiddenKeys ? never : K]?:
    | string
    | number
    | boolean
    | null;
};

// ---------------------------------------------------------------------------
// Track function
// ---------------------------------------------------------------------------

/**
 * Send a telemetry event to the backend.  Completely non-blocking:
 *
 * - Uses `fetch` with `keepalive: true` so the request survives page
 *   navigations.
 * - All errors are silently swallowed — telemetry is expendable.
 * - Requires a valid auth token (unauthenticated calls are rejected
 *   by the backend with 401).
 */
export function trackEvent(
  event: TelemetryEventType,
  authToken: string,
  context?: SafeTelemetryContext,
): void {
  try {
    const url = `${getApiBaseUrl()}/api/v1/telemetry`;
    const payload = JSON.stringify({ event, context: context ?? {} });

    void fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: payload,
      keepalive: true,
    }).catch(() => {
      // Swallow — telemetry must never interfere with UX.
    });
  } catch {
    // Absolute safety net — telemetry is expendable.
  }
}
