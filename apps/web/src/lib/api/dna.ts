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

import type {
  DNAIntelligenceOverview,
  CreatorPatternOut,
  EvidenceOut,
  LearningProposalOut,
} from "./types";

export async function getDNAOverview(options?: ApiClientOptions): Promise<DNAIntelligenceOverview> {
  return apiRequest<DNAIntelligenceOverview>({
    method: "GET",
    path: "/api/v1/dna",
    options,
  });
}

export async function listDNAPatterns(
  params?: { status?: string; direction?: string },
  options?: ApiClientOptions,
): Promise<CreatorPatternOut[]> {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.direction) query.set("direction", params.direction);
  const qStr = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<CreatorPatternOut[]>({
    method: "GET",
    path: `/api/v1/dna/patterns${qStr}`,
    options,
  });
}

export async function listDNAEvidence(
  metric?: string,
  options?: ApiClientOptions,
): Promise<EvidenceOut[]> {
  const path = metric ? `/api/v1/dna/evidence?metric=${encodeURIComponent(metric)}` : "/api/v1/dna/evidence";
  return apiRequest<EvidenceOut[]>({
    method: "GET",
    path,
    options,
  });
}

export async function listDNAProposals(
  status?: string,
  options?: ApiClientOptions,
): Promise<LearningProposalOut[]> {
  const path = status ? `/api/v1/dna/proposals?status=${encodeURIComponent(status)}` : "/api/v1/dna/proposals";
  return apiRequest<LearningProposalOut[]>({
    method: "GET",
    path,
    options,
  });
}

export async function approveDNAProposal(
  proposalId: string,
  options?: ApiClientOptions,
): Promise<any> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/dna/proposals/${proposalId}/approve`,
    options,
  });
}

export async function dismissDNAProposal(
  proposalId: string,
  options?: ApiClientOptions,
): Promise<any> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/dna/proposals/${proposalId}/dismiss`,
    options,
  });
}

export async function runDNALearning(options?: ApiClientOptions): Promise<any> {
  return apiRequest({
    method: "POST",
    path: "/api/v1/dna/learning/run",
    options,
  });
}

