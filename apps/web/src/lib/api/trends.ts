import { apiRequest } from "./client";
import type { ApiClientOptions } from "./client";
import type {
  TrendSignalOut,
  TrendRefreshResponse,
  TrendHealthOut,
} from "./types";

export async function getTrends(
  options?: ApiClientOptions & { niche?: string; source?: string; limit?: number },
): Promise<TrendSignalOut[]> {
  const params = new URLSearchParams();
  if (options?.niche) params.set("niche", options.niche);
  if (options?.source) params.set("source", options.source);
  if (options?.limit) params.set("limit", String(options.limit));
  const qs = params.toString();
  return apiRequest<TrendSignalOut[]>({
    method: "GET",
    path: `/api/v1/trends${qs ? `?${qs}` : ""}`,
    options,
  });
}

export async function refreshTrends(
  options?: ApiClientOptions & { niche?: string },
): Promise<TrendRefreshResponse> {
  const params = new URLSearchParams();
  if (options?.niche) params.set("niche", options.niche);
  const qs = params.toString();
  return apiRequest<TrendRefreshResponse>({
    method: "POST",
    path: `/api/v1/trends/refresh${qs ? `?${qs}` : ""}`,
    options,
  });
}

export async function getTrendsHealth(
  options?: ApiClientOptions,
): Promise<TrendHealthOut> {
  return apiRequest<TrendHealthOut>({
    method: "GET",
    path: "/api/v1/trends/health",
    options,
  });
}
