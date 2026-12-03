import { apiGet } from "./client";

export type CapabilityState = "available" | "planned";

export interface CapabilityStatus {
  id: string;
  name: string;
  phase: string;
  status: CapabilityState;
  description: string;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  current_phase: string;
  timestamp_utc: string;
  capabilities: CapabilityStatus[];
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/api/v1/health", signal);
}
