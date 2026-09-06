import { getApiBaseUrl } from "../env";
import { apiRequest, type ApiClientOptions, ApiError } from "./client";

export type ContentSourceOut = {
  id: string;
  user_id: string;
  source_type: "txt" | "pdf" | "docx" | "youtube_video" | "youtube_channel" | "manual_script";
  source_url?: string | null;
  title: string;
  raw_content: string;
  content_hash: string;
  status: "pending" | "processing" | "ready" | "failed";
  error?: string | null;
  created_at?: string | null;
  processed_at?: string | null;
};

export type ContentSourceIngestResponse = {
  source: ContentSourceOut;
  deduplicated: boolean;
  message: string;
};

export async function ingestFile(
  file: File,
  options?: ApiClientOptions
): Promise<ContentSourceIngestResponse> {
  const baseUrl = (options?.baseUrl ?? getApiBaseUrl()).replace(/\/$/, "");
  const formData = new FormData();
  formData.append("file", file);

  const headers: HeadersInit = {};
  if (options?.authToken) {
    headers.Authorization = `Bearer ${options.authToken}`;
  }

  const res = await fetch(`${baseUrl}/api/v1/ingest/file`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!res.ok) {
    const text = await res.text();
    let detail = "Failed to upload file.";
    try {
      const parsed = JSON.parse(text);
      detail = parsed.detail || detail;
    } catch {
      // ignore
    }
    throw new ApiError(detail, res.status);
  }

  return res.json();
}

export async function ingestYouTube(
  url: string,
  title?: string,
  options?: ApiClientOptions
): Promise<ContentSourceIngestResponse> {
  return apiRequest<ContentSourceIngestResponse>({
    method: "POST",
    path: "/api/v1/ingest/youtube",
    body: { url, title },
    options,
  });
}

export async function listContentSources(
  options?: ApiClientOptions
): Promise<ContentSourceOut[]> {
  return apiRequest<ContentSourceOut[]>({
    method: "GET",
    path: "/api/v1/ingest/sources",
    options,
  });
}
