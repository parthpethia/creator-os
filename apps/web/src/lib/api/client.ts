import { getApiBaseUrl, normalizeApiBaseUrl } from "../env";

export type ApiClientOptions = {
  baseUrl?: string;
  authToken?: string;
  userId?: string;
};

export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

type RequestConfig = {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;
  body?: unknown;
  options?: ApiClientOptions;
};

export async function apiRequest<T>({
  method,
  path,
  body,
  options,
}: RequestConfig): Promise<T> {
  const baseUrl = normalizeApiBaseUrl(options?.baseUrl ?? getApiBaseUrl());
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
  };

  if (options?.authToken) {
    headers.Authorization = `Bearer ${options.authToken}`;
  }
  const response = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  let parsedBody: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      parsedBody = JSON.parse(text);
    } catch {
      parsedBody = text;
    }
  }

  if (!response.ok) {
    const message =
      typeof parsedBody === "object" &&
      parsedBody !== null &&
      "detail" in parsedBody &&
      typeof (parsedBody as { detail?: unknown }).detail === "string"
        ? (parsedBody as { detail: string }).detail
        : `API request failed with status ${response.status}`;

    throw new ApiError(message, response.status, parsedBody);
  }

  return parsedBody as T;
}
