import { apiRequest, type ApiClientOptions } from "./client";
import type { ComparisonActionRequest, ComparisonGenerateRequest, ComparisonOut, ComparativeIntelligenceStatsOut } from "./types";

export async function generateComparisons(
  payload: ComparisonGenerateRequest,
  options?: ApiClientOptions,
): Promise<ComparisonOut> {
  return apiRequest<ComparisonOut>({
    method: "POST",
    path: "/api/v1/comparisons/generate",
    body: payload,
    options,
  });
}

export async function handleComparisonAction(
  comparisonId: string,
  payload: ComparisonActionRequest,
  options?: ApiClientOptions,
): Promise<ComparisonOut> {
  return apiRequest<ComparisonOut>({
    method: "PATCH",
    path: `/api/v1/comparisons/${comparisonId}/action`,
    body: payload,
    options,
  });
}

export async function getComparisonsIntelligence(
  options?: ApiClientOptions,
): Promise<ComparativeIntelligenceStatsOut> {
  return apiRequest<ComparativeIntelligenceStatsOut>({
    method: "GET",
    path: "/api/v1/comparisons/intelligence",
    options,
  });
}
