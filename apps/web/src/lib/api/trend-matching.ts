import { apiRequest } from "./client";
import type { ApiClientOptions } from "./client";
import type {
  TrendMatchOut,
  TrendMatchExplanationOut,
  TrendMatchRefreshResponse,
} from "./types";

export async function getTrendMatches(
  options?: ApiClientOptions & { limit?: number },
): Promise<TrendMatchOut[]> {
  const params = new URLSearchParams();
  if (options?.limit) params.set("limit", String(options.limit));
  const qs = params.toString();
  return apiRequest<TrendMatchOut[]>({
    method: "GET",
    path: `/api/v1/trend-matches${qs ? `?${qs}` : ""}`,
    options,
  });
}

export async function refreshTrendMatches(
  options?: ApiClientOptions,
): Promise<TrendMatchRefreshResponse> {
  return apiRequest<TrendMatchRefreshResponse>({
    method: "POST",
    path: "/api/v1/trend-matches/refresh",
    options,
  });
}

export async function getTrendMatchExplanation(
  matchId: string,
  options?: ApiClientOptions,
): Promise<TrendMatchExplanationOut> {
  return apiRequest<TrendMatchExplanationOut>({
    method: "GET",
    path: `/api/v1/trend-matches/explanations/${matchId}`,
    options,
  });
}
