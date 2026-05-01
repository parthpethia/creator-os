import { apiRequest, type ApiClientOptions } from "./client";
import type { IdeasGenerateRequest, IdeasGenerateResponse } from "./types";

export async function generateIdeas(
  payload: IdeasGenerateRequest = { count: 12 },
  options?: ApiClientOptions,
): Promise<IdeasGenerateResponse> {
  return apiRequest<IdeasGenerateResponse>({
    method: "POST",
    path: "/api/v1/ideas/generate",
    body: payload,
    options,
  });
}

export async function getLatestIdeas(options?: ApiClientOptions): Promise<IdeasGenerateResponse> {
  return apiRequest<IdeasGenerateResponse>({
    method: "GET",
    path: "/api/v1/ideas/latest",
    options,
  });
}
