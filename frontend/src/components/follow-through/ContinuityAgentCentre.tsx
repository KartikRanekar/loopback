import React from "react";
import type { FollowThroughWorkspaceData } from "@/types/case";

interface ContinuityAgentCentreProps {
  summary: FollowThroughWorkspaceData["continuitySummary"] | null;
}

export function ContinuityAgentCentre({ summary }: ContinuityAgentCentreProps) {
  const cards = [
    {
      title: "Pending acknowledgments",
      value:
        summary && summary.pendingAcknowledgmentsCount > 0
          ? `${summary.pendingAcknowledgmentsCount} awaiting acknowledgment`
          : "None detected",
    },
    {
      title: "Upcoming follow-ups",
      value:
        summary && summary.upcomingFollowUpsCount > 0
          ? `${summary.upcomingFollowUpsCount} scheduled`
          : "None scheduled",
    },
    {
      title: "Overdue departmental actions",
      value:
        summary && summary.overdueActionsCount > 0
          ? `${summary.overdueActionsCount} overdue`
          : "None detected",
    },
    {
      title: "Declined referrals",
      value:
        summary && summary.declinedReferralsCount > 0
          ? `${summary.declinedReferralsCount} declined`
          : "None recorded",
    },
    {
      title: "Alternative routing proposals",
      value:
        summary && summary.alternativeProposalsCount > 0
          ? `${summary.alternativeProposalsCount} pending review`
          : "Review & Approve actions appear here when proposed",
    },
    {
      title: "Coordinator approvals required",
      value:
        summary && summary.coordinatorApprovalsRequiredCount > 0
          ? `${summary.coordinatorApprovalsRequiredCount} approval(s) required`
          : "No sensitive escalations pending",
    },
  ];

  return (
    <section
      aria-labelledby="continuity-centre-heading"
      className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-gutter-sm flex-wrap">
            <h2
              id="continuity-centre-heading"
              className="font-headline text-headline-md text-on-surface"
            >
              Continuity Agent action centre
            </h2>
            <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low font-label text-label-sm text-on-surface-variant">
              Backend-confirmed execution only
            </span>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant">
            Monitors acknowledgment deadlines, prepares authorized reminders, and
            proposes alternative routing when referrals stall or are declined.
          </p>
        </div>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-md">
        {cards.map((card) => (
          <div
            key={card.title}
            className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-1"
          >
            <span className="font-label text-label-md text-on-surface">
              {card.title}
            </span>
            <span className="font-body text-body-sm text-on-surface-variant">
              {card.value}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
