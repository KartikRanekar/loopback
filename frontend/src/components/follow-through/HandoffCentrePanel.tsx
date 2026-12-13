"use client";

import React, { useState } from "react";
import { EmptyStateCard } from "@/components/shared/EmptyStateCard";
import type { DepartmentalHandoff, HandoffStatus } from "@/types/case";
import { formatTimestamp } from "@/utils/format";

interface HandoffCentrePanelProps {
  handoffs: DepartmentalHandoff[];
  isBusy: boolean;
  onRequestSendReferral: (handoff: DepartmentalHandoff) => void;
  onSendFollowUp: (handoffId: string) => void;
  onRequestApproveAlternative: (
    handoff: DepartmentalHandoff,
    proposalId: string
  ) => void;
}

const STATUS_STYLE: Record<HandoffStatus, { label: string; className: string }> = {
  draft: {
    label: "Draft",
    className:
      "bg-surface-container-low border border-outline-variant text-on-surface-variant",
  },
  approved: {
    label: "Approved",
    className:
      "bg-surface-container-low border border-outline-variant text-on-surface-variant",
  },
  sent: {
    label: "Sent",
    className: "bg-secondary-container text-on-secondary-container",
  },
  awaiting_acceptance: {
    label: "Awaiting Acceptance",
    className: "bg-tertiary-container text-on-tertiary-container",
  },
  accepted: {
    label: "Accepted",
    className: "bg-primary-container text-on-primary-container",
  },
  in_progress: {
    label: "In Progress",
    className: "bg-primary-container text-on-primary-container",
  },
  completed: {
    label: "Completed",
    className: "bg-primary text-on-primary",
  },
  declined: {
    label: "Declined",
    className: "bg-error-container text-on-error-container",
  },
  overdue: {
    label: "Overdue",
    className: "bg-error-container text-on-error-container",
  },
  escalated: {
    label: "Escalated",
    className: "bg-error-container text-on-error-container",
  },
};

export function HandoffCentrePanel({
  handoffs,
  isBusy,
  onRequestSendReferral,
  onSendFollowUp,
  onRequestApproveAlternative,
}: HandoffCentrePanelProps) {
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  return (
    <section
      aria-labelledby="handoff-centre-heading"
      className="xl:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
    >
      <header className="flex flex-col gap-gutter-sm border-b border-outline-variant pb-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <h2
            id="handoff-centre-heading"
            className="font-headline text-headline-md text-on-surface"
          >
            Departmental handoff centre
          </h2>
          <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant tabular-nums">
            {handoffs.length} active {handoffs.length === 1 ? "handoff" : "handoffs"}
          </span>
        </div>
        <p className="font-body text-body-sm text-on-surface-variant">
          Expandable referral cards tracking human owner, permission validation,
          delivery, acceptance, deadlines, and next action.
        </p>

        <div className="flex flex-wrap items-center gap-1.5 pt-gutter-xs">
          <span className="px-2 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
            Draft
          </span>
          <span className="px-2 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
            Approved
          </span>
          <span className="px-2 py-0.5 rounded-full bg-secondary-container font-label text-label-sm text-on-secondary-container">
            Sent
          </span>
          <span className="px-2 py-0.5 rounded-full bg-tertiary-container font-label text-label-sm text-on-tertiary-container">
            Awaiting Acceptance
          </span>
          <span className="px-2 py-0.5 rounded-full bg-primary-container font-label text-label-sm text-on-primary-container">
            Accepted
          </span>
          <span className="px-2 py-0.5 rounded-full bg-primary-container font-label text-label-sm text-on-primary-container">
            In Progress
          </span>
          <span className="px-2 py-0.5 rounded-full bg-primary font-label text-label-sm text-on-primary">
            Completed
          </span>
          <span className="px-2 py-0.5 rounded-full bg-error-container font-label text-label-sm text-on-error-container">
            Declined / Overdue / Escalated
          </span>
        </div>
      </header>

      {handoffs.length === 0 ? (
        <EmptyStateCard
          icon="assignment_ind"
          title="No departmental referrals dispatched"
          description="Once a support plan is approved in Stage 3, each departmental referral will appear here with its assigned owner, delivery confirmation, acceptance status, and acknowledgment deadline."
        />
      ) : (
        <div className="flex flex-col gap-gutter-md">
          {handoffs.map((handoff) => {
            const style = STATUS_STYLE[handoff.status];
            const isExpanded = Boolean(expanded[handoff.id]);

            return (
              <article
                key={handoff.id}
                className="rounded-lg border border-outline-variant bg-surface p-gutter-md flex flex-col gap-gutter-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                  <div className="flex flex-col gap-0.5">
                    <div className="flex items-center gap-gutter-sm flex-wrap">
                      <h3 className="font-headline text-headline-sm text-on-surface">
                        {handoff.departmentName}
                      </h3>
                      <span
                        className={`px-2.5 py-0.5 rounded-full font-label text-label-sm ${style.className}`}
                      >
                        {style.label}
                      </span>
                    </div>
                    <p className="font-body text-body-sm text-on-surface-variant">
                      Owner: {handoff.assignedOwner || "Unassigned"} ·{" "}
                      {handoff.acceptanceStatusLabel}
                    </p>
                  </div>

                  <button
                    type="button"
                    aria-expanded={isExpanded}
                    onClick={() =>
                      setExpanded((prev) => ({
                        ...prev,
                        [handoff.id]: !prev[handoff.id],
                      }))
                    }
                    className="px-3 py-1 rounded-full bg-surface-container-lowest border border-outline-variant font-label text-label-sm text-primary hover:bg-primary-container"
                  >
                    {isExpanded ? "Hide details" : "Inspect handoff"}
                  </button>
                </div>

                <p className="font-body text-body-sm text-on-surface">
                  {handoff.taskSummary}
                </p>

                {isExpanded ? (
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs pt-gutter-sm border-t border-outline-variant text-body-sm">
                    <div>
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Permission validated
                      </dt>
                      <dd className="font-body text-on-surface">
                        {handoff.permissionValidated ? "Verified" : "Blocked"}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Provider delivery status
                      </dt>
                      <dd className="font-body text-on-surface">
                        {handoff.deliveryConfirmed
                          ? handoff.deliveryProviderStatus || "Confirmed by provider"
                          : "Not confirmed by provider"}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Acknowledgment deadline
                      </dt>
                      <dd className="font-body text-on-surface tabular-nums">
                        {formatTimestamp(handoff.acknowledgmentDeadline)}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-label text-label-sm text-on-surface-variant">
                        Next action
                      </dt>
                      <dd className="font-body text-on-surface">
                        {handoff.nextAction || "Awaiting update"}
                      </dd>
                    </div>
                  </dl>
                ) : null}

                {handoff.declinedReason ? (
                  <p className="font-body text-body-sm text-on-error-container bg-error-container rounded-md px-3 py-2">
                    Declined reason: {handoff.declinedReason}
                  </p>
                ) : null}

                {handoff.alternativeProposal ? (
                  <div className="rounded-md bg-tertiary-container border border-outline-variant p-3 flex flex-wrap items-center justify-between gap-gutter-sm">
                    <div className="flex flex-col gap-0.5">
                      <span className="font-label text-label-sm text-on-tertiary-container">
                        Alternative routing proposal:{" "}
                        {handoff.alternativeProposal.targetDepartmentName}
                      </span>
                      <span className="font-body text-body-sm text-on-tertiary-container/90">
                        {handoff.alternativeProposal.rationale}
                      </span>
                    </div>
                    {handoff.alternativeProposal.status === "pending_review" ? (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onRequestApproveAlternative(
                            handoff,
                            handoff.alternativeProposal!.id
                          )
                        }
                        className="px-3.5 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50"
                      >
                        Approve Alternative
                      </button>
                    ) : null}
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center gap-gutter-sm pt-gutter-xs">
                  {handoff.status === "approved" && handoff.permissionValidated ? (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => onRequestSendReferral(handoff)}
                      className="px-4 py-1.5 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-hover disabled:opacity-50"
                    >
                      Send Referral
                    </button>
                  ) : null}

                  {(handoff.status === "sent" ||
                    handoff.status === "awaiting_acceptance" ||
                    handoff.status === "overdue") ? (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => onSendFollowUp(handoff.id)}
                      className="px-4 py-1.5 rounded-full bg-surface-container-lowest border border-outline-variant text-primary font-label text-label-sm hover:bg-primary-container disabled:opacity-50"
                    >
                      Send Follow-Up Reminder
                    </button>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
