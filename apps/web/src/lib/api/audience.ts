import { apiRequest, type ApiClientOptions } from "./client";
import type {
  AudienceAnalyzeResponse,
  AudienceLatestResponse,
  AudiencePersonaOut,
  AudienceUpdateRequest,
} from "./types";

export async function analyzeAudience(
  options?: ApiClientOptions,
): Promise<AudienceAnalyzeResponse> {
  return apiRequest<AudienceAnalyzeResponse>({
    method: "POST",
    path: "/api/v1/audience/analyze",
    body: { refresh: true },
    options,
  });
}

export async function getLatestAudience(
  options?: ApiClientOptions,
): Promise<AudienceLatestResponse> {
  return apiRequest<AudienceLatestResponse>({
    method: "GET",
    path: "/api/v1/audience/latest",
    options,
  });
}

export async function updateAudiencePersona(
  payload: AudienceUpdateRequest,
  options?: ApiClientOptions,
): Promise<AudiencePersonaOut> {
  return apiRequest<AudiencePersonaOut>({
    method: "PATCH",
    path: "/api/v1/audience",
    body: payload,
    options,
  });
}
