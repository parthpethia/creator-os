import { apiRequest, type ApiClientOptions } from "./client";

// --- Types ---

export interface AnalyticsOverview {
  total_views: number;
  total_reach?: number;
  total_likes: number;
  total_comments: number;
  total_shares: number;
  total_saves: number;
  avg_engagement_rate: number | null;
  avg_performance_score: number | null;
  net_followers: number;
  content_count: number;
  avg_views_per_content: number;
  avg_reach_per_content?: number;
  period_days: number;
  changes: Record<string, number> | null;
  connected_platforms: string[];
  has_data: boolean;
}

export interface ContentPerformanceItem {
  id: string;
  platform: string;
  platform_content_id: string;
  content_type: string;
  title: string | null;
  caption: string | null;
  url: string | null;
  thumbnail_url: string | null;
  published_at: string | null;
  duration_seconds: number | null;
  performance: {
    views: number | null;
    reach?: number | null;
    likes: number | null;
    comments: number | null;
    shares: number | null;
    saves: number | null;
    engagement_rate: number | null;
    avg_view_percentage: number | null;
    performance_score: number | null;
    snapshot_at: string | null;
  };
}

export interface ContentListResponse {
  items: ContentPerformanceItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ContentDetail {
  content: Record<string, unknown>;
  latest_metrics: Record<string, unknown>;
  timeline: Record<string, unknown>[];
  baseline: Record<string, number>;
  comparison: Record<string, number>;
}

export interface TrendDataPoint {
  date: string;
  views: number;
  likes: number;
  comments: number;
  content_count: number;
  avg_engagement_rate: number | null;
}

export interface TrendsResponse {
  trends: TrendDataPoint[];
  period_days: number;
  granularity: string;
}

export interface PerformanceInsight {
  id: string;
  insight_type: string;
  title: string;
  observation: string | null;
  evidence: string | null;
  interpretation: string | null;
  recommendation: string | null;
  confidence: number | null;
  status: string;
  created_at: string;
}

// --- API Functions ---

export async function getAnalyticsOverview(
  params?: { platform?: string; days?: number },
  options?: ApiClientOptions,
): Promise<AnalyticsOverview> {
  const searchParams = new URLSearchParams();
  if (params?.platform) searchParams.set("platform", params.platform);
  if (params?.days) searchParams.set("days", params.days.toString());
  const query = searchParams.toString();

  return apiRequest<AnalyticsOverview>({
    method: "GET",
    path: `/api/v1/analytics/overview${query ? `?${query}` : ""}`,
    options,
  });
}

export async function getAnalyticsContent(
  params?: {
    platform?: string;
    content_type?: string;
    sort_by?: string;
    sort_desc?: boolean;
    limit?: number;
    offset?: number;
  },
  options?: ApiClientOptions,
): Promise<ContentListResponse> {
  const searchParams = new URLSearchParams();
  if (params?.platform) searchParams.set("platform", params.platform);
  if (params?.content_type) searchParams.set("content_type", params.content_type);
  if (params?.sort_by) searchParams.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) searchParams.set("sort_desc", params.sort_desc.toString());
  if (params?.limit) searchParams.set("limit", params.limit.toString());
  if (params?.offset) searchParams.set("offset", params.offset.toString());
  const query = searchParams.toString();

  return apiRequest<ContentListResponse>({
    method: "GET",
    path: `/api/v1/analytics/content${query ? `?${query}` : ""}`,
    options,
  });
}

export async function getContentDetail(
  contentId: string,
  options?: ApiClientOptions,
): Promise<ContentDetail> {
  return apiRequest<ContentDetail>({
    method: "GET",
    path: `/api/v1/analytics/content/${contentId}`,
    options,
  });
}

export async function getAnalyticsTrends(
  params?: { platform?: string; days?: number },
  options?: ApiClientOptions,
): Promise<TrendsResponse> {
  const searchParams = new URLSearchParams();
  if (params?.platform) searchParams.set("platform", params.platform);
  if (params?.days) searchParams.set("days", params.days.toString());
  const query = searchParams.toString();

  return apiRequest<TrendsResponse>({
    method: "GET",
    path: `/api/v1/analytics/trends${query ? `?${query}` : ""}`,
    options,
  });
}

export async function getTopContent(
  params?: { platform?: string; limit?: number },
  options?: ApiClientOptions,
): Promise<{ top_performing: unknown[]; worst_performing: unknown[] }> {
  const searchParams = new URLSearchParams();
  if (params?.platform) searchParams.set("platform", params.platform);
  if (params?.limit) searchParams.set("limit", params.limit.toString());
  const query = searchParams.toString();

  return apiRequest({
    method: "GET",
    path: `/api/v1/analytics/top-content${query ? `?${query}` : ""}`,
    options,
  });
}

export async function getPerformanceInsights(
  params?: { status?: string; limit?: number },
  options?: ApiClientOptions,
): Promise<PerformanceInsight[]> {
  const searchParams = new URLSearchParams();
  if (params?.status) searchParams.set("status", params.status);
  if (params?.limit) searchParams.set("limit", params.limit.toString());
  const query = searchParams.toString();

  return apiRequest<PerformanceInsight[]>({
    method: "GET",
    path: `/api/v1/analytics/insights${query ? `?${query}` : ""}`,
    options,
  });
}

export async function triggerAIAnalysis(
  contentId?: string,
  options?: ApiClientOptions,
): Promise<Record<string, unknown>> {
  const searchParams = new URLSearchParams();
  if (contentId) searchParams.set("content_id", contentId);
  const query = searchParams.toString();

  return apiRequest({
    method: "POST",
    path: `/api/v1/analytics/ai/analyze${query ? `?${query}` : ""}`,
    options,
  });
}

export async function applyInsight(
  insightId: string,
  options?: ApiClientOptions,
): Promise<{ status: string }> {
  return apiRequest({ method: "POST", path: `/api/v1/analytics/insights/${insightId}/apply`, options });
}

export async function dismissInsight(
  insightId: string,
  options?: ApiClientOptions,
): Promise<{ status: string }> {
  return apiRequest({ method: "POST", path: `/api/v1/analytics/insights/${insightId}/dismiss`, options });
}
