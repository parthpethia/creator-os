import { apiRequest, ApiClientOptions } from "./client";
import { WorkspaceStateOut, WorkspaceStateUpdateIn } from "./types";

export async function getWorkspaceState(
  options?: ApiClientOptions
): Promise<WorkspaceStateOut> {
  return apiRequest<WorkspaceStateOut>({
    method: "GET",
    path: "/api/v1/workspace/state",
    options,
  });
}

export async function updateWorkspaceState(
  updates: WorkspaceStateUpdateIn,
  options?: ApiClientOptions
): Promise<WorkspaceStateOut> {
  return apiRequest<WorkspaceStateOut>({
    method: "PATCH",
    path: "/api/v1/workspace/state",
    body: updates,
    options,
  });
}
