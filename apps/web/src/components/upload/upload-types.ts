export type UploadStatus =
  | "queued"
  | "preparing"
  | "uploading"
  | "processing"
  | "ready"
  | "failed"
  | "blocked"
  | "unsupported";

export type UploadSource = "file" | "paste" | "youtube";

export type UploadItem = {
  id: string;
  name: string;
  status: UploadStatus;
  source: UploadSource;
  sourceType?: string | null;
  sourceId?: string | null;
  sourceUrl?: string | null;
  fileType?: string | null;
  rawText?: string | null;
  serverId?: string;
  contentFormat?: string | null;
  contentType?: string | null;
  povType?: string | null;
  durationSeconds?: number | null;
  error?: string | null;
  deduplicated?: boolean;
  retryCount?: number;
};

export type ContentStyle = "short-form" | "long-form" | "mixed";
