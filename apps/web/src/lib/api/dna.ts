import { apiRequest, type ApiClientOptions } from "./client";
import type {
  CreatorProfileOut,
  CreatorProfileUpdateRequest,
  DnaAnalyzeRequest,
  DnaAnalyzeResponse,
  DnaLatestResponse,
} from "./types";

export async function analyzeCreatorDNA(
  payload: DnaAnalyzeRequest = { refresh: true },
  options?: ApiClientOptions,
): Promise<DnaAnalyzeResponse> {
  return apiRequest<DnaAnalyzeResponse>({
    method: "POST",
    path: "/api/v1/dna/analyze",
    body: payload,
    options,
  });
}

export async function getLatestDNA(options?: ApiClientOptions): Promise<DnaLatestResponse> {
  return apiRequest<DnaLatestResponse>({
    method: "GET",
    path: "/api/v1/dna/latest",
    options,
  });
}

export async function updateCreatorDNA(
  payload: CreatorProfileUpdateRequest,
  options?: ApiClientOptions,
): Promise<CreatorProfileOut> {
  return apiRequest<CreatorProfileOut>({
    method: "PATCH",
    path: "/api/v1/dna",
    body: payload,
    options,
  });
}
