import { apiRequest, type ApiClientOptions } from "./client";
import type {
  ScriptGenerateRequest,
  ScriptGenerateResponse,
  ScriptLatestResponse,
  ScriptSaveDraftRequest,
  ScriptSaveDraftResponse,
  ScriptUploadRequest,
  ScriptUploadResponse,
  ScriptPublishRequest,
} from "./types";

export async function uploadScripts(
  payload: ScriptUploadRequest,
  options?: ApiClientOptions,
): Promise<ScriptUploadResponse> {
  return apiRequest<ScriptUploadResponse>({
    method: "POST",
    path: "/api/v1/scripts/upload",
    body: payload,
    options,
  });
}

export async function generateScript(
  payload: ScriptGenerateRequest,
  options?: ApiClientOptions,
): Promise<ScriptGenerateResponse> {
  return apiRequest<ScriptGenerateResponse>({
    method: "POST",
    path: "/api/v1/scripts/generate",
    body: payload,
    options,
  });
}

export async function getLatestScript(options?: ApiClientOptions): Promise<ScriptLatestResponse> {
  return apiRequest<ScriptLatestResponse>({
    method: "GET",
    path: "/api/v1/scripts/latest",
    options,
  });
}

export async function saveDraftScript(
  payload: ScriptSaveDraftRequest,
  options?: ApiClientOptions,
): Promise<ScriptSaveDraftResponse> {
  return apiRequest<ScriptSaveDraftResponse>({
    method: "POST",
    path: "/api/v1/scripts/save-draft",
    body: payload,
    options,
  });
}

export async function publishScript(
  scriptId: string,
  payload: ScriptPublishRequest = { is_published: true },
  options?: ApiClientOptions,
): Promise<ScriptSaveDraftResponse> {
  return apiRequest<ScriptSaveDraftResponse>({
    method: "PATCH",
    path: `/api/v1/scripts/${scriptId}/publish`,
    body: payload,
    options,
  });
}

export async function rewriteSection(
  payload: import("./types").SectionRewriteRequest,
  options?: ApiClientOptions,
): Promise<import("./types").SectionRewriteResponse> {
  return apiRequest<import("./types").SectionRewriteResponse>({
    method: "POST",
    path: "/api/v1/scripts/section/rewrite",
    body: payload,
    options,
  });
}

export async function auditScript(
  scriptId: string,
  options?: ApiClientOptions,
): Promise<import("./types").ScriptAuditResponse> {
  return apiRequest<import("./types").ScriptAuditResponse>({
    method: "POST",
    path: `/api/v1/scripts/${scriptId}/audit`,
    options,
  });
}

export async function getScriptById(
  scriptId: string,
  options?: ApiClientOptions,
): Promise<import("./types").GeneratedScriptOut> {
  return apiRequest<import("./types").GeneratedScriptOut>({
    method: "GET",
    path: `/api/v1/scripts/${scriptId}`,
    options,
  });
}

export async function updateScript(
  scriptId: string,
  payload: import("./types").ScriptUpdateRequest,
  options?: ApiClientOptions,
): Promise<import("./types").GeneratedScriptOut> {
  return apiRequest<import("./types").GeneratedScriptOut>({
    method: "PATCH",
    path: `/api/v1/scripts/${scriptId}`,
    body: payload,
    options,
  });
}

export async function listScripts(
  status?: string,
  options?: ApiClientOptions,
): Promise<import("./types").GeneratedScriptOut[]> {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiRequest<import("./types").GeneratedScriptOut[]>({
    method: "GET",
    path: `/api/v1/scripts${query}`,
    options,
  });
}

