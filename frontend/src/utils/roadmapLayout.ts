import type { RoadmapAction } from "@/services/api/journey";

export interface LaidOutAction {
  action: RoadmapAction;
  /** 1 for actions that can start straight away, then one more per dependency. */
  level: number;
  row: number;
}

/** Actions arrive from the backend already in dependency order, with no cycles. */
export function layoutActions(actions: RoadmapAction[]): LaidOutAction[] {
  const levels = new Map<string, number>();
  const rows = new Map<number, number>();
  return actions.map((action) => {
    const level =
      1 + Math.max(0, ...action.dependsOn.map((key) => levels.get(key) ?? 0));
    const row = rows.get(level) ?? 0;
    levels.set(action.key, level);
    rows.set(level, row + 1);
    return { action, level, row };
  });
}

/** Actions nothing else waits for. These lead into the final outcome. */
export function finalActionKeys(actions: RoadmapAction[]): Set<string> {
  const needed = new Set(actions.flatMap((action) => action.dependsOn));
  return new Set(actions.map((a) => a.key).filter((key) => !needed.has(key)));
}

export function formatDay(iso: string | null, timeZone: string): string {
  if (!iso) return "Date to be confirmed";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    timeZone,
  }).format(new Date(iso));
}

export function formatDayRange(
  start: string | null,
  end: string | null,
  timeZone: string
): string {
  const from = formatDay(start, timeZone);
  const to = formatDay(end, timeZone);
  return from === to ? from : `${from} – ${to}`;
}

export function formatWorkingDays(days: number): string {
  return `${days} working ${days === 1 ? "day" : "days"}`;
}
