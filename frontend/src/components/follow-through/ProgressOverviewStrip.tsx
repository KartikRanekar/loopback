import React from "react";
import type { FollowThroughWorkspaceData } from "@/types/case";
import { formatCount } from "@/utils/format";

interface ProgressOverviewStripProps {
  metrics: FollowThroughWorkspaceData["metrics"] | null;
}

export function ProgressOverviewStrip({ metrics }: ProgressOverviewStripProps) {
  const items = [
    { label: "Referrals prepared", value: formatCount(metrics?.referralsPrepared) },
    { label: "Referrals sent", value: formatCount(metrics?.referralsSent) },
    { label: "Accepted handoffs", value: formatCount(metrics?.acceptedHandoffs) },
    { label: "Awaiting ack", value: formatCount(metrics?.awaitingAck) },
    { label: "Overdue actions", value: formatCount(metrics?.overdueActions) },
    { label: "Completed tasks", value: formatCount(metrics?.completedTasks) },
  ];

  return (
    <section
      aria-label="Case progress overview"
      className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-gutter-md"
    >
      {items.map((item) => (
        <div
          key={item.label}
          className="bg-surface-container-lowest border border-outline-variant rounded-lg p-gutter-md flex flex-col gap-1"
        >
          <span className="font-label text-label-sm text-on-surface-variant">
            {item.label}
          </span>
          <span className="font-headline text-headline-sm text-on-surface tabular-nums">
            {item.value}
          </span>
        </div>
      ))}
    </section>
  );
}
