import { apiRequest, type ApiClientOptions } from "./client";
import type { VoiceProfileResponse } from "./types";

export async function getVoiceProfile(
  options?: ApiClientOptions,
): Promise<VoiceProfileResponse> {
  return apiRequest<VoiceProfileResponse>({
    method: "GET",
    path: "/api/v1/voice/profile",
    options,
  });
}
