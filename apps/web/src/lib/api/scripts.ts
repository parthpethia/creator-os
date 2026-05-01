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
