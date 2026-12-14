"use client";

import React, { useMemo, useState } from "react";
import { Icon } from "@/components/journey/JourneyFrame";
import type {
  Roadmap,
  RoadmapAction,
  TimelineStatus,
} from "@/services/api/journey";
import {
  finalActionKeys,
  formatDay,
  formatDayRange,
  formatWorkingDays,
  layoutActions,
} from "@/utils/roadmapLayout";

const COLUMN = 200;
const COLUMN_GAP = 56;
const NODE = 136;
const ROW_GAP = 16;

const STATUS: Record<
  TimelineStatus,
  { label: string; icon: string; style: string }
> = {
  planned: {
    label: "Planned",
    icon: "event",
    style: "bg-surface-container-low text-on-surface-variant",
  },
  awaiting_update: {
    label: "Awaiting department update",
    icon: "hourglass_top",
    style: "bg-tertiary-container text-on-tertiary-container",
  },
  in_progress: {
    label: "In progress",
    icon: "autorenew",
    style: "bg-primary-container text-on-primary-container",
  },
  completed: {
    label: "Completed",
    icon: "check_circle",
    style: "bg-primary text-on-primary",
  },
};

export function StatusChip({ status }: { status: TimelineStatus }) {
  const { label, icon, style } = STATUS[status];
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-label text-label-sm w-fit max-w-full ${style}`}
    >
      <Icon name={icon} className="text-body-sm" />
      <span className="truncate">{label}</span>
    </span>
  );
}

function Detail({ term, children }: { term: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-on-surface-variant">{term}</dt>
      <dd className="text-on-surface">{children}</dd>
    </div>
  );
}

interface RoadmapFlowProps {
  roadmap: Roadmap;
  timeZone: string;
}

/** The connected roadmap. Once approved, the same picture shows dates and real progress. */
export function RoadmapFlow({ roadmap, timeZone }: RoadmapFlowProps) {
  /** An action key, or "problem" / "outcome" for the two ends. */
  const [selected, setSelected] = useState(roadmap.actions[0]?.key ?? "problem");
  const laidOut = useMemo(() => layoutActions(roadmap.actions), [roadmap.actions]);
  const lastKeys = useMemo(
    () => finalActionKeys(roadmap.actions),
    [roadmap.actions]
  );
  const approved = roadmap.status === "approved";
  const allDone = roadmap.completedCount === roadmap.actions.length;
  const byKey = new Map(roadmap.actions.map((a) => [a.key, a]));

  const columnSize = (level: number) =>
    laidOut.filter((n) => n.level === level).length;
  const outcomeColumn = Math.max(0, ...laidOut.map((n) => n.level)) + 1;
  const rowCount = Math.max(1, ...laidOut.map((n) => n.row + 1));
  const stackHeight = (count: number) => count * NODE + (count - 1) * ROW_GAP;
  const height = stackHeight(rowCount);
  const width = (outcomeColumn + 1) * COLUMN + outcomeColumn * COLUMN_GAP;
  const left = (column: number) => column * (COLUMN + COLUMN_GAP);

  // Each column is centred, so short columns line up with tall ones.
  const position = new Map(
    laidOut.map((n) => [
      n.action.key,
      {
        x: left(n.level),
        y: (height - stackHeight(columnSize(n.level))) / 2 + n.row * (NODE + ROW_GAP),
      },
    ])
  );
  const problemAt = { x: 0, y: (height - NODE) / 2 };
  const outcomeAt = { x: left(outcomeColumn), y: (height - NODE) / 2 };

  const edges = laidOut.flatMap(({ action }) => {
    const to = position.get(action.key)!;
    const sources = action.dependsOn.length
      ? action.dependsOn.map((key) => position.get(key) ?? problemAt)
      : [problemAt];
    const incoming = sources.map((from) => ({ from, to }));
    return lastKeys.has(action.key)
      ? [...incoming, { from: to, to: outcomeAt }]
      : incoming;
  });

  const dates = (action: RoadmapAction) => {
    if (action.actualCompletedAt) {
      return `Completed ${formatDay(action.actualCompletedAt, timeZone)}`;
    }
    return approved
      ? `Planned ${formatDayRange(action.plannedStart, action.plannedEnd, timeZone)}`
      : `About ${formatWorkingDays(action.estimatedDays)}`;
  };

  const node = (
    key: string,
    icon: string,
    eyebrow: string,
    title: string,
    note: string,
    status?: TimelineStatus
  ) => {
    const isEnd = key === "problem" || key === "outcome";
    const look =
      selected === key
        ? "border-primary ring-1 ring-primary bg-secondary-container"
        : isEnd
        ? "border-tertiary bg-tertiary-container hover:border-primary"
        : "border-outline-variant bg-surface-container-lowest hover:border-primary";
    return (
      <button
        type="button"
        aria-pressed={selected === key}
        onClick={() => setSelected(key)}
        className={`w-full h-full text-left rounded-lg border p-3 flex flex-col gap-1 transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary ${look}`}
      >
        <span className="flex items-center gap-1.5 font-label text-label-sm text-on-surface-variant min-w-0 w-full">
          <Icon name={icon} className="text-body-lg text-primary shrink-0" />
          <span className="truncate">{eyebrow}</span>
        </span>
        <span className="font-label text-label-md text-on-surface line-clamp-2">
          {title}
        </span>
        <span className="font-body text-label-sm text-on-surface-variant mt-auto">
          {note}
        </span>
        {status && approved ? <StatusChip status={status} /> : null}
      </button>
    );
  };

  const problemNode = node(
    "problem",
    "person",
    "Where you are now",
    "Your situation",
    "Select to read"
  );
  const outcomeNode = node(
    "outcome",
    "flag",
    "Where this leads",
    "Your support outcome",
    !approved
      ? "What you are working towards"
      : allDone
      ? "All steps completed"
      : `Estimated ${formatDay(roadmap.outcomePlannedFor, timeZone)}`
  );
  const actionNode = (action: RoadmapAction) =>
    node(
      action.key,
      action.icon,
      action.departmentName,
      action.title,
      dates(action),
      action.status
    );

  const active = byKey.get(selected);

  return (
    <div className="flex flex-col gap-gutter-md">
      {/* Wide screens: a connected map with one real line per dependency. */}
      <div className="hidden md:block overflow-x-auto p-1">
        <div className="relative mx-auto" style={{ width, height }}>
          <svg
            width={width}
            height={height}
            className="absolute inset-0"
            aria-hidden="true"
          >
            <defs>
              <marker
                id="roadmap-arrow"
                viewBox="0 0 8 8"
                refX="7"
                refY="4"
                markerWidth="7"
                markerHeight="7"
                orient="auto"
              >
                <path d="M0 0 8 4 0 8z" className="fill-secondary" />
              </marker>
            </defs>
            {edges.map(({ from, to }) => {
              const x1 = from.x + COLUMN;
              const y1 = from.y + NODE / 2;
              const x2 = to.x - 2;
              const y2 = to.y + NODE / 2;
              // Bend in the gap beside the target, so long lines pass behind other nodes.
              const bend = x2 - COLUMN_GAP / 2;
              return (
                <path
                  key={`${x1}-${y1}-${x2}-${y2}`}
                  data-testid="roadmap-edge"
                  d={`M${x1} ${y1} H${to.x - COLUMN_GAP} C${bend} ${y1} ${bend} ${y2} ${x2} ${y2}`}
                  className="roadmap-flow-line stroke-secondary fill-none"
                  strokeWidth={1.75}
                  markerEnd="url(#roadmap-arrow)"
                />
              );
            })}
          </svg>
          <ol aria-label="Support roadmap">
            {[
              { key: "problem", at: problemAt, content: problemNode },
              ...laidOut.map(({ action }) => ({
                key: action.key,
                at: position.get(action.key)!,
                content: actionNode(action),
              })),
              { key: "outcome", at: outcomeAt, content: outcomeNode },
            ].map(({ key, at, content }) => (
              <li
                key={key}
                className="absolute"
                style={{ left: at.x, top: at.y, width: COLUMN, height: NODE }}
              >
                {content}
              </li>
            ))}
          </ol>
        </div>
      </div>

      {/* Small screens: the same steps as a connected vertical path. */}
      <ol
        aria-label="Support roadmap steps"
        className="md:hidden flex flex-col gap-gutter-md border-l-2 border-dashed border-secondary ml-2 pl-gutter-md"
      >
        <li>{problemNode}</li>
        {laidOut.map(({ action }) => (
          <li key={action.key}>{actionNode(action)}</li>
        ))}
        <li>{outcomeNode}</li>
      </ol>

      <div
        aria-live="polite"
        data-testid="roadmap-detail"
        className="rounded-lg bg-secondary-container border border-outline-variant p-gutter-md"
      >
        {active ? (
          <div className="flex flex-col gap-gutter-sm">
            <div className="flex flex-wrap items-center gap-gutter-sm">
              <h3 className="font-label text-label-lg text-on-surface">
                {active.title}
              </h3>
              <span className="font-body text-body-sm text-on-surface-variant">
                {active.departmentName}
              </span>
              {approved ? <StatusChip status={active.status} /> : null}
            </div>
            <p className="font-body text-body-sm text-on-surface">
              {active.description}
            </p>
            <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md font-body text-body-sm">
              <Detail
                term={approved ? "Planned dates (estimated)" : "Estimated time"}
              >
                {approved
                  ? `${formatDayRange(active.plannedStart, active.plannedEnd, timeZone)} · `
                  : ""}
                {formatWorkingDays(active.estimatedDays)}
              </Detail>
              <Detail term="Starts after">
                {active.dependsOn.map((key) => byKey.get(key)?.title).join(", ") ||
                  "Can start straight away"}
              </Detail>
              <Detail term="Why this step matters">{active.whyNeeded}</Detail>
              <Detail
                term={
                  active.verifiedResult
                    ? "Result recorded by the department"
                    : "Expected result"
                }
              >
                {active.verifiedResult ?? active.expectedOutcome}
              </Detail>
              {active.actualStartedAt || active.actualCompletedAt ? (
                <Detail term="Actual dates">
                  {active.actualStartedAt
                    ? `Started ${formatDay(active.actualStartedAt, timeZone)}. `
                    : ""}
                  {active.actualCompletedAt
                    ? `Completed ${formatDay(active.actualCompletedAt, timeZone)}.`
                    : ""}
                </Detail>
              ) : null}
            </dl>
          </div>
        ) : (
          <p className="font-body text-body-sm text-on-surface">
            {selected === "problem"
              ? roadmap.problemStatement
              : roadmap.expectedOutcome}
          </p>
        )}
      </div>
    </div>
  );
}
