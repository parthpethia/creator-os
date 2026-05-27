import { apiRequest } from "./client";
import type { ApiClientOptions } from "./client";
import type {
  OpportunityExpansionOut,
  OpportunityExpansionExplanationOut,
  OpportunityExpansionGenerateResponse,
} from "./types";

export async function getOpportunityExpansions(
  trendMatchId: string,
  options?: ApiClientOptions,
): Promise<OpportunityExpansionOut[]> {
  return apiRequest<OpportunityExpansionOut[]>({
    method: "GET",
    path: `/api/v1/opportunity-expansions/${trendMatchId}`,
    options,
  });
}

export async function generateOpportunityExpansions(
  trendMatchId: string,
  options?: ApiClientOptions,
): Promise<OpportunityExpansionGenerateResponse> {
  return apiRequest<OpportunityExpansionGenerateResponse>({
    method: "POST",
    path: `/api/v1/opportunity-expansions/generate/${trendMatchId}`,
    options,
  });
}

export async function getExpansionExplanation(
  expansionId: string,
  options?: ApiClientOptions,
): Promise<OpportunityExpansionExplanationOut> {
  return apiRequest<OpportunityExpansionExplanationOut>({
    method: "GET",
    path: `/api/v1/opportunity-expansions/explanations/${expansionId}`,
    options,
  });
}
