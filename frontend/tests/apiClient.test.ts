import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest } from "@/services/api/client";

describe("apiRequest client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("classifies FastAPI 404 Not Found as endpoint_unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Not Found" }), {
        status: 404,
        headers: { "content-type": "application/json" },
      })
    );

    await expect(apiRequest("/api/v1/cases")).rejects.toMatchObject({
      name: "ApiError",
      kind: "endpoint_unavailable",
      status: 404,
    });
  });

  it("classifies domain 404 with custom detail or error envelope as not_found", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "case_not_found", message: "Case abc was not found." },
        }),
        {
          status: 404,
          headers: { "content-type": "application/json" },
        }
      )
    );

    await expect(apiRequest("/api/v1/cases/abc")).rejects.toMatchObject({
      name: "ApiError",
      kind: "not_found",
      errorCode: "case_not_found",
      message: "Case abc was not found.",
      status: 404,
    });
  });

  it("extracts structured FastAPI AppError messages on 422 responses", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "query_not_support_related",
            message: "Submitted input does not appear to be a student-support request.",
          },
        }),
        {
          status: 422,
          headers: { "content-type": "application/json" },
        }
      )
    );

    await expect(
      apiRequest("/api/v1/intake", { method: "POST", body: { query: "hello" } })
    ).rejects.toMatchObject({
      name: "ApiError",
      kind: "validation_error",
      errorCode: "query_not_support_related",
      message: "Submitted input does not appear to be a student-support request.",
      status: 422,
    });
  });

  it("classifies network errors without fabricating responses", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));

    try {
      await apiRequest("/api/v1/health");
      expect.unreachable("Expected apiRequest to throw");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect((error as ApiError).kind).toBe("network_error");
    }
  });
});
