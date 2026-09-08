import { apiRequest, type ApiClientOptions } from "./client";

// --- Types ---

export interface SocialConnection {
  id: string | null;
  platform: string;
  platform_account_id: string | null;
  username: string | null;
  display_name: string | null;
  profile_picture_url: string | null;
  subscriber_count: number | null;
  access_status: string;
  last_synced_at: string | null;
  token_expires_at: string | null;
  scopes: string[];
  created_at: string | null;
}

export interface ConnectionListResponse {
  connections: SocialConnection[];
  available_platforms: string[];
  total: number;
}

export interface OAuthAuthorizeResponse {
  platform: string;
  authorization_url: string;
  state: string;
}

export interface SyncResponse {
  platform: string;
  content_synced: number;
  metrics_synced: number;
  status: string;
  errors: string[];
}

// --- API Functions ---

export async function listConnections(
  options?: ApiClientOptions,
): Promise<ConnectionListResponse> {
  return apiRequest<ConnectionListResponse>({
    method: "GET",
    path: "/api/v1/platforms/connections",
    options,
  });
}

export async function getAuthorizationUrl(
  platform: string,
  redirectUri: string,
  options?: ApiClientOptions,
): Promise<OAuthAuthorizeResponse> {
  const params = new URLSearchParams({
    redirect_uri: redirectUri,
  });
  return apiRequest<OAuthAuthorizeResponse>({
    method: "GET",
    path: `/api/v1/platforms/${platform}/authorize?${params.toString()}`,
    options,
  });
}

export async function syncPlatform(
  platform: string,
  options?: ApiClientOptions,
): Promise<SyncResponse> {
  return apiRequest<SyncResponse>({
    method: "POST",
    path: `/api/v1/platforms/${platform}/sync`,
    options,
  });
}

export async function exchangeOAuthCallback(
  platform: string,
  data: {
    code: string;
    state: string;
    redirect_uri: string;
  },
  options?: ApiClientOptions,
): Promise<{
  status: string;
  platform: string;
  platform_account_id: string;
  username?: string;
  display_name?: string;
  message?: string;
}> {
  return apiRequest({
    method: "POST",
    path: `/api/v1/platforms/${platform}/callback`,
    body: data,
    options,
  });
}

export async function disconnectPlatform(
  platform: string,
  options?: ApiClientOptions,
): Promise<{ status: string; platform: string }> {
  return apiRequest<{ status: string; platform: string }>({
    method: "DELETE",
    path: `/api/v1/platforms/${platform}/disconnect`,
    options,
  });
}

