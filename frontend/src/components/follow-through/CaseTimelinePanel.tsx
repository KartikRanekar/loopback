import React from "react";
import type { CaseTimelineEvent } from "@/types/case";
import { formatTimestamp } from "@/utils/format";

interface CaseTimelinePanelProps {
  events: CaseTimelineEvent[];
}

const DEFAULT_CHECKPOINTS: Array<{ title: string; subtitle: string }> = [
  {
    title: "Case created & support plan approved",
    subtitle: "Awaiting case record",
  },
  {
    title: "Referral prepared & sent",
    subtitle: "Handoff Agent · Pending",
  },
  {
    title: "Department acknowledgment & task progress",
    subtitle: "Departmental recipient · Pending",
  },
  {
    title: "Reminders, reassignment & alternative routing",
    subtitle: "Continuity Agent · Conditional",
  },
  {
    title: "Resolution reported & student notified",
    subtitle: "Authorized email channel · Pending",
  },
  {
    title: "Coordinator closure approval",
    subtitle: "Mandatory human sign-off",
  },
];

export function CaseTimelinePanel({ events }: CaseTimelinePanelProps) {
  return (
    <section
      aria-labelledby="case-timeline-heading"
      className="xl:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
    >
      <header className="flex items-center justify-between gap-gutter-sm border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-0.5">
          <h2
            id="case-timeline-heading"
            className="font-headline text-headline-sm text-on-surface"
          >
            Interactive case timeline
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Timestamp, actor or agent, action, and execution result.
          </p>
        </div>
        <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low font-label text-label-sm text-on-surface-variant tabular-nums">
          {events.length > 0 ? `${events.length} events` : "Lifecycle checkpoints"}
        </span>
      </header>

      {events.length > 0 ? (
        <ol className="relative border-l border-outline-variant ml-3 pl-5 flex flex-col gap-gutter-sm">
          {events.map((ev) => {
            const dotClass =
              ev.status === "completed"
                ? "bg-primary"
                : ev.status === "error"
                ? "bg-error"
                : ev.status === "warning"
                ? "bg-tertiary"
                : "bg-outline-variant";

            return (
              <li key={ev.id} className="relative">
                <span
                  className={`absolute -left-[25px] top-1 w-2.5 h-2.5 rounded-full border-2 border-surface-container-lowest ${dotClass}`}
                />
                <p className="font-label text-label-sm text-on-surface">
                  {ev.action}
                </p>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {ev.actor} · {ev.result} · {formatTimestamp(ev.timestamp)}
                </p>
              </li>
            );
          })}
        </ol>
      ) : (
        <ol className="relative border-l border-outline-variant ml-3 pl-5 flex flex-col gap-gutter-sm">
          {DEFAULT_CHECKPOINTS.map((cp) => (
            <li key={cp.title} className="relative">
              <span className="absolute -left-[25px] top-1 w-2.5 h-2.5 rounded-full bg-outline-variant border-2 border-surface-container-lowest" />
              <p className="font-label text-label-sm text-on-surface">{cp.title}</p>
              <p className="font-body text-body-sm text-on-surface-variant">
                {cp.subtitle}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
