export type UploadStatus = "queued" | "preparing" | "uploading" | "ready" | "blocked" | "unsupported";

export type UploadSource = "file" | "paste";

export type UploadItem = {
  id: string;
  name: string;
  status: UploadStatus;
  source: UploadSource;
  fileType?: string | null;
  rawText?: string | null;
  serverId?: string;
};

export type ContentStyle = "short-form" | "long-form" | "mixed";
