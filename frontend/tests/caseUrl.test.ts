import { describe, expect, it } from "vitest";
import { buildEngineRoute, buildSettingsRoute } from "@/utils/caseUrl";

describe("caseUrl utilities", () => {
  it("builds engine stage routes without inventing a caseId", () => {
    expect(buildEngineRoute("intake")).toBe("/engine/intake");
    expect(buildEngineRoute("permissions", null)).toBe("/engine/permissions");
    expect(buildEngineRoute("routing", "")).toBe("/engine/routing");
    expect(buildSettingsRoute(null)).toBe("/engine/settings");
  });

  it("preserves caseId query parameter across all stages", () => {
    expect(buildEngineRoute("intake", "case-123")).toBe(
      "/engine/intake?caseId=case-123"
    );
    expect(buildEngineRoute("permissions", "case-123")).toBe(
      "/engine/permissions?caseId=case-123"
    );
    expect(buildEngineRoute("routing", "case-123")).toBe(
      "/engine/routing?caseId=case-123"
    );
    expect(buildEngineRoute("follow-through", "case-123")).toBe(
      "/engine/follow-through?caseId=case-123"
    );
    expect(buildSettingsRoute("case-123")).toBe(
      "/engine/settings?caseId=case-123"
    );
  });
});
