import { apiRequest, type ApiClientOptions } from "./client";
import type {
  CustomIdeaRequest,
  IdeaOut,
  IdeasGenerateRequest,
  IdeasGenerateResponse,
} from "./types";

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

export async function saveIdea(
  ideaId: string,
  isSaved: boolean = true,
  options?: ApiClientOptions,
): Promise<IdeaOut> {
  return apiRequest<IdeaOut>({
    method: "PATCH",
    path: `/api/v1/ideas/${ideaId}/save`,
    body: { is_saved: isSaved },
    options,
  });
}

export async function createCustomIdea(
  payload: CustomIdeaRequest,
  options?: ApiClientOptions,
): Promise<IdeaOut> {
  return apiRequest<IdeaOut>({
    method: "POST",
    path: "/api/v1/ideas/custom",
    body: payload,
    options,
  });
}

export async function regenerateSimilarIdea(
  ideaId: string,
  options?: ApiClientOptions,
): Promise<IdeaOut> {
  return apiRequest<IdeaOut>({
    method: "POST",
    path: `/api/v1/ideas/${ideaId}/regenerate-similar`,
    options,
  });
}

export async function recordIdeaFeedback(
  ideaId: string,
  action: string,
  notes?: string,
  options?: ApiClientOptions,
): Promise<any> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/ideas/${ideaId}/feedback`,
    body: { idea_id: ideaId, action, notes },
    options,
  });
}

export async function getIdeaEvidence(
  ideaId: string,
  options?: ApiClientOptions,
): Promise<any> {
  return apiRequest({
    method: "GET",
    path: `/api/v1/ideas/${ideaId}/evidence`,
    options,
  });
}

export async function getIdeaAttribution(
  ideaId: string,
  options?: ApiClientOptions,
): Promise<any> {
  return apiRequest({
    method: "GET",
    path: `/api/v1/ideas/${ideaId}/attribution`,
    options,
  });
}

