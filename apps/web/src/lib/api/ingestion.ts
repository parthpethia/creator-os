import { getApiBaseUrl } from "../env";
import { apiRequest, type ApiClientOptions, ApiError } from "./client";

export type ContentSourceOut = {
  id: string;
  user_id: string;
  source_type:
    | "paste"
    | "txt"
    | "pdf"
    | "docx"
    | "youtube"
    | "youtube_video"
    | "youtube_channel"
    | "manual_script";
  source_url?: string | null;
  canonical_url?: string | null;
  external_source_id?: string | null;
  url_format?: string | null;
  title: string;
  raw_content: string;
  content_hash: string;
  content_id?: string | null;
  language?: string | null;
  content_format?: "short_form" | "long_form" | "mixed" | "unknown" | null;
  content_type?: string | null;
  pov_type?: string | null;
  duration_seconds?: number | null;
  transcript_segments?: Array<{ start: number; duration: number; text: string }> | null;
  metadata?: Record<string, any>;
  extraction_status?: string | null;
  processing_status?: string | null;
  status: "pending" | "processing" | "retrying" | "ready" | "completed" | "failed";
  retry_count?: number;
  error?: string | null;
  created_at?: string | null;
  processed_at?: string | null;
};

export type ContentSourceIngestResponse = {
  source: ContentSourceOut;
  deduplicated: boolean;
  message: string;
  content_id?: string | null;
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

export async function retryContentSource(
  sourceId: string,
  options?: ApiClientOptions
): Promise<ContentSourceIngestResponse> {
  return apiRequest<ContentSourceIngestResponse>({
    method: "POST",
    path: `/api/v1/ingest/sources/${sourceId}/retry`,
    options,
  });
}

export async function listContentSources(
  params?: { limit?: number; offset?: number },
  options?: ApiClientOptions
): Promise<ContentSourceOut[]> {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<ContentSourceOut[]>({
    method: "GET",
    path: `/api/v1/ingest/sources${suffix}`,
    options,
  });
}
