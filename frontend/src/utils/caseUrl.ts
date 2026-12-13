import type { EngineStage } from "@/types/case";

export function buildEngineRoute(stage: EngineStage, caseId?: string | null): string {
  const base = `/engine/${stage}`;
  if (!caseId) {
    return base;
  }
  const params = new URLSearchParams({ caseId });
  return `${base}?${params.toString()}`;
}

export function buildSettingsRoute(caseId?: string | null): string {
  if (!caseId) {
    return "/engine/settings";
  }
  const params = new URLSearchParams({ caseId });
  return `/engine/settings?${params.toString()}`;
}
