import { apiRequest } from "@/services/api/client";
import type { HealthStatus } from "@/types/case";

/**
 * Queries the implemented FastAPI liveness endpoint: GET /api/v1/health.
 */
export async function fetchApiHealth(signal?: AbortSignal): Promise<HealthStatus> {
  return apiRequest<HealthStatus>("/api/v1/health", {
    method: "GET",
    signal,
    timeoutMs: 6000,
  });
}
