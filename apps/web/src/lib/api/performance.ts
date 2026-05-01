import { apiRequest, type ApiClientOptions } from "./client";
import type {
  PerformanceSnapshotIn,
  PerformanceSnapshotOut,
  PerformanceIntelligenceOut,
} from "./types";

export async function createSnapshot(
  payload: PerformanceSnapshotIn,
  options?: ApiClientOptions,
): Promise<PerformanceSnapshotOut> {
  return apiRequest<PerformanceSnapshotOut>({
    method: "POST",
    path: "/api/v1/performance/snapshots",
    body: payload,
    options,
  });
}

export async function listSnapshots(
  options?: ApiClientOptions,
): Promise<PerformanceSnapshotOut[]> {
  return apiRequest<PerformanceSnapshotOut[]>({
    method: "GET",
    path: "/api/v1/performance/snapshots",
    options,
  });
}

export async function getPerformanceIntelligence(
  options?: ApiClientOptions,
): Promise<PerformanceIntelligenceOut> {
  return apiRequest<PerformanceIntelligenceOut>({
    method: "GET",
    path: "/api/v1/performance/intelligence",
    options,
  });
}
