import type { UploadItem, UploadSource, UploadStatus } from "../../components/upload/upload-types";
import type { ContentSourceOut } from "../api/ingestion";
import type { WorkspaceStateOut } from "../api/types";

export type { ContentSourceOut };

export function mapSourceStatusToUploadStatus(source: {
  status?: string | null;
  processing_status?: string | null;
}): UploadStatus {
  const s = (source.status || "").toLowerCase();
  const proc = (source.processing_status || "").toLowerCase();
  if (s === "failed" || proc === "failed") return "failed";
  if (s === "retrying" || s === "processing" || proc === "processing") return "processing";
  if (s === "pending" || proc === "pending") return "preparing";
  if (s === "ready" || s === "completed" || proc === "completed") return "ready";
  return "ready";
}

export function mapSourceTypeToOrigin(sourceType?: string | null): UploadSource {
  const t = (sourceType || "").toLowerCase();
  if (t.includes("youtube")) return "youtube";
  if (t === "paste" || t === "manual_script") return "paste";
  return "file";
}

export function mapContentSourceToUploadItem(src: {
  id: string;
  source_type: string;
  source_url?: string | null;
  title?: string | null;
  raw_content?: string | null;
  status?: string | null;
  processing_status?: string | null;
  content_id?: string | null;
  content_format?: string | null;
  content_type?: string | null;
  pov_type?: string | null;
  duration_seconds?: number | null;
  retry_count?: number;
  error?: string | null;
}): UploadItem {
  return {
    id: src.id,
    sourceId: src.id,
    serverId: src.content_id ?? src.id,
    name: src.title || src.source_url || "Uploaded script",
    status: mapSourceStatusToUploadStatus(src),
    source: mapSourceTypeToOrigin(src.source_type),
    sourceType: src.source_type,
    sourceUrl: src.source_url ?? null,
    rawText: src.raw_content ?? null,
    contentFormat: src.content_format ?? null,
    contentType: src.content_type ?? null,
    povType: src.pov_type ?? null,
    durationSeconds: src.duration_seconds ?? null,
    retryCount: src.retry_count ?? 0,
    error: src.error ?? null,
  };
}

export function summarizeCorpusState(
  items: UploadItem[],
  workspaceState?: Pick<WorkspaceStateOut, "corpus_ready" | "onboarding_status" | "dna_status"> | null,
) {
  const readyCount = items.filter((item) => item.status === "ready").length;
  const failedCount = items.filter((item) => item.status === "failed" || item.status === "queued").length;
  const processingCount = items.filter(
    (item) => item.status === "uploading" || item.status === "preparing" || item.status === "processing",
  ).length;
  const hasReadyUploads = readyCount > 0 || Boolean(workspaceState?.corpus_ready);
  const canAnalyzeDna = hasReadyUploads && processingCount === 0;

  return {
    readyCount,
    failedCount,
    processingCount,
    hasReadyUploads,
    canAnalyzeDna,
  };
}

export function resolveRetryStrategy(item: UploadItem): "source_retry" | "text_reupload" | "reselect_file" {
  if (item.sourceId) {
    return "source_retry";
  }
  if (item.rawText && item.rawText.trim()) {
    return "text_reupload";
  }
  return "reselect_file";
}
