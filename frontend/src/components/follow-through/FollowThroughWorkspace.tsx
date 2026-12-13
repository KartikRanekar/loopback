"use client";

import React, { useState } from "react";
import { CaseStateNotice } from "@/components/layout/CaseStateNotice";
import { useEngineHelpPanel } from "@/components/layout/EngineShell";
import { HelpGuidanceCallout } from "@/components/layout/HelpGuidanceCallout";
import { StageStepper } from "@/components/layout/StageStepper";
import { CaseTimelinePanel } from "@/components/follow-through/CaseTimelinePanel";
import { ContinuityAgentCentre } from "@/components/follow-through/ContinuityAgentCentre";
import { EmailCentrePanel } from "@/components/follow-through/EmailCentrePanel";
import { HandoffCentrePanel } from "@/components/follow-through/HandoffCentrePanel";
import { ProgressOverviewStrip } from "@/components/follow-through/ProgressOverviewStrip";
import { ConfirmationDialog } from "@/components/shared/ConfirmationDialog";
import { FeedbackBanner, type BannerTone } from "@/components/shared/FeedbackBanner";
import { useCaseContext } from "@/context/CaseContext";
import {
  approveAlternativeRoutingProposal,
  approveCaseClosure,
  fetchFollowThroughWorkspace,
  sendCommunicationEmail,
  sendDepartmentReferral,
  sendHandoffFollowUp,
  updateResolutionReportDraft,
} from "@/services/api/cases";
import { formatApiErrorMessage, isAbortError } from "@/services/api/client";
import type {
  DepartmentalHandoff,
  EmailDispatchRecord,
  FollowThroughWorkspaceData,
} from "@/types/case";

export function FollowThroughWorkspace() {
  const { helpOpen, setHelpOpen } = useEngineHelpPanel();
  const {
    caseId,
    isLoadingCase,
    caseError,
    refreshCase,
    selectCaseId,
  } = useCaseContext();

  const [ftData, setFtData] = useState<FollowThroughWorkspaceData | null>(null);
  const [ftError, setFtError] = useState<string | null>(null);
  const [isLoadingFt, setIsLoadingFt] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [feedback, setFeedback] = useState<{
    tone: BannerTone;
    message: string;
  } | null>(null);

  const [pendingReferralSend, setPendingReferralSend] =
    useState<DepartmentalHandoff | null>(null);
  const [pendingAltApproval, setPendingAltApproval] = useState<{
    handoff: DepartmentalHandoff;
    proposalId: string;
  } | null>(null);
  const [pendingEmailSend, setPendingEmailSend] =
    useState<EmailDispatchRecord | null>(null);
  const [closureDialogOpen, setClosureDialogOpen] = useState(false);
  const [closureOutcomeNotes, setClosureOutcomeNotes] = useState("");

  const abortRef = React.useRef<AbortController | null>(null);

  const loadFollowThrough = React.useCallback(async () => {
    abortRef.current?.abort();
    if (!caseId) {
      setFtData(null);
      setFtError(null);
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoadingFt(true);
    setFtError(null);

    try {
      const data = await fetchFollowThroughWorkspace(caseId, controller.signal);
      if (!controller.signal.aborted) {
        setFtData(data);
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setFtData(null);
        setFtError(
          formatApiErrorMessage(
            error,
            "Follow-through workspace endpoint is unavailable."
          )
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingFt(false);
      }
    }
  }, [caseId]);

  React.useEffect(() => {
    void loadFollowThrough();
    return () => {
      abortRef.current?.abort();
    };
  }, [loadFollowThrough]);

  const runMutation = async (
    action: () => Promise<FollowThroughWorkspaceData>,
    successMsg: string
  ) => {
    if (isMutating) return;
    setIsMutating(true);
    setFeedback(null);
    try {
      const updated = await action();
      setFtData(updated);
      setFeedback({ tone: "success", message: successMsg });
      void refreshCase();
    } catch (error) {
      setFeedback({
        tone: "error",
        message: formatApiErrorMessage(error, "Unable to complete action."),
      });
    } finally {
      setIsMutating(false);
      setPendingReferralSend(null);
      setPendingAltApproval(null);
      setPendingEmailSend(null);
      setClosureDialogOpen(false);
    }
  };

  return (
    <>
      <section className="flex flex-col gap-gutter-lg border-b border-outline-variant pb-gutter-xl">
        <div className="flex flex-col gap-gutter-xs max-w-3xl">
          <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            A referral is not a resolution.
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            Track ownership, manage delays and verify that every approved support
            action reaches its intended outcome.
          </p>
        </div>

        <StageStepper currentStage="follow-through" caseId={caseId} />
      </section>

      <HelpGuidanceCallout
        open={helpOpen}
        icon="verified"
        title="Closed-loop verification rules"
        body="Sent referrals are never treated as accepted, and accepted handoffs are never treated as resolved. Student-facing notifications exclude internal agent logs, private departmental notes, and restricted documents. Coordinator approval is mandatory for case closure."
        onClose={() => setHelpOpen(false)}
      />

      <CaseStateNotice
        caseId={caseId}
        isLoading={isLoadingCase}
        error={caseError}
        onRetry={() => {
          void refreshCase();
          void loadFollowThrough();
        }}
        onClearCase={() => selectCaseId(null)}
      />

      {caseId && !caseError && ftError ? (
        <FeedbackBanner
          tone="error"
          message={ftError}
          onRetry={() => void loadFollowThrough()}
        />
      ) : null}

      <ProgressOverviewStrip metrics={ftData?.metrics ?? null} />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
        <HandoffCentrePanel
          handoffs={ftData?.handoffs ?? []}
          isBusy={isMutating || isLoadingFt}
          onRequestSendReferral={(handoff) => setPendingReferralSend(handoff)}
          onSendFollowUp={(handoffId) => {
            if (!caseId) return;
            void runMutation(
              () => sendHandoffFollowUp(caseId, handoffId),
              "Acknowledgment follow-up reminder dispatched."
            );
          }}
          onRequestApproveAlternative={(handoff, proposalId) =>
            setPendingAltApproval({ handoff, proposalId })
          }
        />
        <CaseTimelinePanel events={ftData?.timeline ?? []} />
      </div>

      <ContinuityAgentCentre summary={ftData?.continuitySummary ?? null} />

      <EmailCentrePanel
        hasCase={Boolean(caseId)}
        isBusy={isMutating || isLoadingFt}
        emails={ftData?.emails ?? []}
        resolutionReport={ftData?.resolutionReport ?? null}
        onRequestSendEmail={(email) => setPendingEmailSend(email)}
        onSaveReportDraft={async (draft) => {
          if (!caseId) return;
          await runMutation(
            () => updateResolutionReportDraft(caseId, draft),
            "Resolution report draft updated."
          );
        }}
        onNotice={(msg) => setFeedback({ tone: "error", message: msg })}
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
        <section
          aria-labelledby="final-resolution-heading"
          className="xl:col-span-7 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
        >
          <header className="flex flex-col gap-1 border-b border-outline-variant pb-gutter-md">
            <h2
              id="final-resolution-heading"
              className="font-headline text-headline-md text-on-surface"
            >
              Final resolution &amp; case closure
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Unresolved cases cannot be closed autonomously. Coordinator approval is
              mandatory.
            </p>
          </header>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
            <div
              className={`rounded-lg border p-gutter-md flex flex-col gap-gutter-xs ${
                ftData?.caseOutcomeState === "resolved_pending_approval" ||
                ftData?.caseOutcomeState === "closed"
                  ? "border-primary bg-primary-container/20"
                  : "border-outline-variant bg-surface"
              }`}
            >
              <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm w-fit">
                RESOLVED STATE
              </span>
              <p className="font-body text-body-sm text-on-surface-variant">
                Required departmental tasks completed, outcomes verified, and student
                update delivered or recorded.
              </p>
            </div>
            <div
              className={`rounded-lg border p-gutter-md flex flex-col gap-gutter-xs ${
                ftData?.caseOutcomeState === "escalated_open"
                  ? "border-tertiary bg-tertiary-container/30"
                  : "border-outline-variant bg-surface"
              }`}
            >
              <span className="px-2.5 py-0.5 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm w-fit">
                ESCALATED / STILL OPEN
              </span>
              <p className="font-body text-body-sm text-on-surface-variant">
                Outstanding tasks remain, escalation reason and responsible owner
                recorded, no automatic closure.
              </p>
            </div>
          </div>

          <footer className="flex flex-wrap items-center justify-between gap-gutter-sm pt-gutter-sm border-t border-outline-variant">
            <button
              type="button"
              onClick={() => {
                if (!caseId) {
                  setFeedback({
                    tone: "error",
                    message:
                      "No active case is selected. Load an approved routing plan from Stage 3 before reviewing case outcomes.",
                  });
                  return;
                }
                void loadFollowThrough();
              }}
              className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change"
            >
              Review Case Outcome
            </button>

            <button
              type="button"
              disabled={!(ftData?.canApproveClosure ?? false) || isMutating}
              onClick={() => setClosureDialogOpen(true)}
              title={
                ftData?.closureBlockingReasons.join(" ") ||
                "All required departmental handoffs and outcome verifications must complete before closure approval."
              }
              className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
            >
              <span className="material-symbols-outlined text-body-md" aria-hidden="true">
                check_circle
              </span>
              <span>
                {ftData?.caseOutcomeState === "closed"
                  ? "Case Closed"
                  : "Approve Case Closure"}
              </span>
            </button>
          </footer>

          {feedback ? (
            <FeedbackBanner
              tone={feedback.tone}
              message={feedback.message}
              onDismiss={() => setFeedback(null)}
            />
          ) : null}
        </section>

        <section
          aria-labelledby="audit-details-heading"
          className="xl:col-span-5 bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
        >
          <header className="flex flex-col gap-1 border-b border-outline-variant pb-gutter-md">
            <h2
              id="audit-details-heading"
              className="font-headline text-headline-sm text-on-surface"
            >
              Automation &amp; audit details
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Actor attribution and execution state across the support lifecycle.
            </p>
          </header>

          <dl className="flex flex-col gap-gutter-xs">
            <div className="flex items-center justify-between py-2 border-b border-outline-variant">
              <dt className="font-label text-label-sm text-on-surface">
                Coordinator
              </dt>
              <dd className="font-body text-body-sm text-on-surface-variant">
                {ftData?.auditActors.coordinator ?? "Human approval required"}
              </dd>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-outline-variant">
              <dt className="font-label text-label-sm text-on-surface">
                Handoff Agent
              </dt>
              <dd className="font-body text-body-sm text-on-surface-variant">
                {ftData?.auditActors.handoffAgent ?? "Idle"}
              </dd>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-outline-variant">
              <dt className="font-label text-label-sm text-on-surface">
                Continuity Agent
              </dt>
              <dd className="font-body text-body-sm text-on-surface-variant">
                {ftData?.auditActors.continuityAgent ?? "Idle"}
              </dd>
            </div>
            <div className="flex items-center justify-between py-2">
              <dt className="font-label text-label-sm text-on-surface">
                Departmental recipient
              </dt>
              <dd className="font-body text-body-sm text-on-surface-variant">
                {ftData?.auditActors.departmentalRecipient ?? "Awaiting referral"}
              </dd>
            </div>
          </dl>
        </section>
      </div>

      <ConfirmationDialog
        open={Boolean(pendingReferralSend)}
        title={`Send referral to ${pendingReferralSend?.departmentName ?? "department"}?`}
        description="This will dispatch the permission-filtered referral package through the configured backend email provider. Sending a referral marks it as Sent—not Accepted or Resolved."
        confirmLabel="Confirm & Send Referral"
        isSubmitting={isMutating}
        onCancel={() => setPendingReferralSend(null)}
        onConfirm={() => {
          if (!caseId || !pendingReferralSend) return;
          void runMutation(
            () => sendDepartmentReferral(caseId, pendingReferralSend.id),
            `Referral dispatched to ${pendingReferralSend.departmentName}.`
          );
        }}
      />

      <ConfirmationDialog
        open={Boolean(pendingAltApproval)}
        title="Approve alternative routing proposal?"
        description={`Confirm reassigning or extending support to ${
          pendingAltApproval?.handoff.alternativeProposal?.targetDepartmentName ??
          "the proposed department"
        } within verified consent boundaries.`}
        confirmLabel="Approve Alternative Routing"
        isSubmitting={isMutating}
        onCancel={() => setPendingAltApproval(null)}
        onConfirm={() => {
          if (!caseId || !pendingAltApproval) return;
          void runMutation(
            () =>
              approveAlternativeRoutingProposal(
                caseId,
                pendingAltApproval.handoff.id,
                pendingAltApproval.proposalId
              ),
            "Alternative routing proposal approved."
          );
        }}
      />

      <ConfirmationDialog
        open={Boolean(pendingEmailSend)}
        title={`Dispatch "${pendingEmailSend?.subject ?? "email"}"?`}
        description={`Confirm sending this communication to ${
          pendingEmailSend?.recipientLabel ?? "the verified recipient"
        } via the configured backend provider.`}
        confirmLabel="Confirm & Send"
        isSubmitting={isMutating}
        onCancel={() => setPendingEmailSend(null)}
        onConfirm={() => {
          if (!caseId || !pendingEmailSend) return;
          setIsMutating(true);
          void sendCommunicationEmail(caseId, pendingEmailSend.id)
            .then(() => loadFollowThrough())
            .then(() => {
              setFeedback({
                tone: "success",
                message: "Communication dispatched via backend provider.",
              });
            })
            .catch((err) => {
              setFeedback({
                tone: "error",
                message: formatApiErrorMessage(err, "Email dispatch failed."),
              });
            })
            .finally(() => {
              setIsMutating(false);
              setPendingEmailSend(null);
            });
        }}
      />

      <ConfirmationDialog
        open={closureDialogOpen}
        title="Approve final case closure?"
        description="Confirm that all required departmental actions have reached a verified outcome and record your final coordinator closure notes."
        confirmLabel="Confirm & Close Case"
        isSubmitting={isMutating}
        onCancel={() => setClosureDialogOpen(false)}
        onConfirm={() => {
          if (!caseId || !closureOutcomeNotes.trim()) return;
          void runMutation(
            () => approveCaseClosure(caseId, closureOutcomeNotes.trim()),
            "Case closure approved and recorded."
          );
        }}
      >
        <div className="flex flex-col gap-1">
          <label
            htmlFor="closure-outcome-notes"
            className="font-label text-label-sm text-on-surface"
          >
            Verified outcome summary (required)
          </label>
          <textarea
            id="closure-outcome-notes"
            rows={3}
            value={closureOutcomeNotes}
            onChange={(e) => setClosureOutcomeNotes(e.target.value)}
            placeholder="Record the verified resolution outcome..."
            className="w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
          />
        </div>
      </ConfirmationDialog>
    </>
  );
}
