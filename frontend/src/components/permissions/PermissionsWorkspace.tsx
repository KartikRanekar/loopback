"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CaseStateNotice } from "@/components/layout/CaseStateNotice";
import { useEngineHelpPanel } from "@/components/layout/EngineShell";
import { HelpGuidanceCallout } from "@/components/layout/HelpGuidanceCallout";
import { StageStepper } from "@/components/layout/StageStepper";
import { CommunicationPreviewPanel } from "@/components/permissions/CommunicationPreviewPanel";
import { ConsentAgentActivity } from "@/components/permissions/ConsentAgentActivity";
import { ConsentStatusPanel } from "@/components/permissions/ConsentStatusPanel";
import { DocumentCentrePanel } from "@/components/permissions/DocumentCentrePanel";
import { PermissionsReviewBar } from "@/components/permissions/PermissionsReviewBar";
import { SharingMatrixPanel } from "@/components/permissions/SharingMatrixPanel";
import { ConfirmationDialog } from "@/components/shared/ConfirmationDialog";
import { FeedbackBanner, type BannerTone } from "@/components/shared/FeedbackBanner";
import { useCaseContext } from "@/context/CaseContext";
import {
  approvePermissionsPlan,
  evaluatePermissionsPlan,
  fetchPermissionsWorkspace,
  requestConsentClarification,
  requestDocumentFromStudent,
  requestStudentConsent,
  saveDepartmentReferralNote,
  uploadSupportingDocument,
} from "@/services/api/cases";
import { formatApiErrorMessage, isAbortError } from "@/services/api/client";
import type { PermissionsWorkspaceData } from "@/types/case";
import { buildEngineRoute } from "@/utils/caseUrl";

export function PermissionsWorkspace() {
  const router = useRouter();
  const { helpOpen, setHelpOpen } = useEngineHelpPanel();
  const {
    caseId,
    caseRecord,
    isLoadingCase,
    caseError,
    refreshCase,
    selectCaseId,
  } = useCaseContext();

  const [permData, setPermData] = useState<PermissionsWorkspaceData | null>(null);
  const [permError, setPermError] = useState<string | null>(null);
  const [isLoadingPerm, setIsLoadingPerm] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [selectedDeptId, setSelectedDeptId] = useState<string | null>(null);
  const [noteDraft, setNoteDraft] = useState("");
  const [feedback, setFeedback] = useState<{
    tone: BannerTone;
    message: string;
  } | null>(null);
  const [confirmAction, setConfirmAction] = useState<
    null | "request_consent" | "approve_plan"
  >(null);

  const abortRef = useRef<AbortController | null>(null);

  const loadPermissions = useCallback(async () => {
    abortRef.current?.abort();
    if (!caseId) {
      setPermData(null);
      setPermError(null);
      setSelectedDeptId(null);
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoadingPerm(true);
    setPermError(null);

    try {
      const data = await fetchPermissionsWorkspace(caseId, controller.signal);
      if (!controller.signal.aborted) {
        setPermData(data);
        setSelectedDeptId((prev) => {
          if (prev && data.departments.some((d) => d.departmentId === prev)) {
            return prev;
          }
          return data.departments[0]?.departmentId ?? null;
        });
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setPermData(null);
        setPermError(
          formatApiErrorMessage(
            error,
            "Permissions workspace endpoint is unavailable."
          )
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingPerm(false);
      }
    }
  }, [caseId]);

  useEffect(() => {
    void loadPermissions();
    return () => {
      abortRef.current?.abort();
    };
  }, [loadPermissions]);

  const selectedDepartment = useMemo(() => {
    if (!permData || !selectedDeptId) return null;
    return (
      permData.departments.find((d) => d.departmentId === selectedDeptId) ?? null
    );
  }, [permData, selectedDeptId]);

  useEffect(() => {
    setNoteDraft(selectedDepartment?.coordinatorReferralNote ?? "");
  }, [selectedDepartment]);

  const runMutation = async (
    action: () => Promise<PermissionsWorkspaceData>,
    successMsg: string
  ) => {
    if (isMutating) return;
    setIsMutating(true);
    setFeedback(null);
    try {
      const updated = await action();
      setPermData(updated);
      setFeedback({ tone: "success", message: successMsg });
      void refreshCase();
    } catch (error) {
      setFeedback({
        tone: "error",
        message: formatApiErrorMessage(error, "Unable to complete action."),
      });
    } finally {
      setIsMutating(false);
      setConfirmAction(null);
    }
  };

  return (
    <>
      <section className="flex flex-col gap-gutter-lg border-b border-outline-variant pb-gutter-xl">
        <div className="flex flex-col gap-gutter-xs max-w-3xl">
          <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            Information should follow the task, not the student everywhere.
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            Review who needs access to which information before initiating any
            departmental referral.
          </p>
        </div>

        <StageStepper currentStage="permissions" caseId={caseId} />
      </section>

      <HelpGuidanceCallout
        open={helpOpen}
        icon="shield_lock"
        title="Responsible data handling rules"
        body="Coordinators can request student consent but cannot manufacture or override consent on a student's behalf. Restricted fields are automatically excluded from departmental previews until verified consent is recorded."
        onClose={() => setHelpOpen(false)}
      />

      <CaseStateNotice
        caseId={caseId}
        isLoading={isLoadingCase}
        error={caseError}
        onRetry={() => {
          void refreshCase();
          void loadPermissions();
        }}
        onClearCase={() => selectCaseId(null)}
      />

      {caseId && !caseError && permError ? (
        <FeedbackBanner
          tone="error"
          message={permError}
          onRetry={() => void loadPermissions()}
        />
      ) : null}

      <section
        aria-label="Current case context"
        className="bg-surface-container-lowest border border-outline-variant rounded-lg px-gutter-lg py-gutter-md flex flex-col md:flex-row md:items-center justify-between gap-gutter-md"
      >
        <div className="flex flex-col gap-1 min-w-0">
          <div className="flex items-center gap-gutter-sm flex-wrap">
            <span className="font-label text-label-sm text-on-surface-variant uppercase tracking-wider">
              Case reference
            </span>
            <span className="px-2.5 py-0.5 rounded-full bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface-variant">
              {caseRecord?.caseId ?? (caseId ? `Case ${caseId}` : "No active case selected")}
            </span>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant text-pretty">
            {caseRecord?.intake.problemSummary ||
              "Structured problem summary will appear here once a verified case is loaded from Stage 1."}
          </p>
        </div>

        <Link
          href={buildEngineRoute("intake", caseId)}
          className="inline-flex items-center gap-gutter-xs px-4 py-2 rounded-full bg-surface border border-outline-variant font-label text-label-md text-primary hover:bg-primary-container transition-colors duration-state-change shrink-0 w-fit"
        >
          <span className="material-symbols-outlined text-body-md" aria-hidden="true">
            arrow_back
          </span>
          <span>Return to Understand</span>
        </Link>
      </section>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
        <ConsentStatusPanel consentRecord={permData?.consentRecord ?? null} />
        <ConsentAgentActivity
          statusLabel={isLoadingPerm ? "Loading" : permData?.agentStatus ?? "Idle"}
          steps={permData?.agentSteps ?? []}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
        <SharingMatrixPanel
          departments={permData?.departments ?? []}
          selectedDepartmentId={selectedDeptId}
          onSelectDepartment={setSelectedDeptId}
        />
        <CommunicationPreviewPanel
          selectedDepartment={selectedDepartment}
          noteDraft={noteDraft}
          onChangeNoteDraft={setNoteDraft}
        />
      </div>

      <DocumentCentrePanel
        hasCase={Boolean(caseId)}
        isBusy={isMutating}
        documents={permData?.documents ?? []}
        onRequestDocument={async (title) => {
          if (!caseId) return;
          await runMutation(
            () => requestDocumentFromStudent(caseId, title),
            "Document request dispatched."
          );
        }}
        onRequestConsentClarification={async (msg) => {
          if (!caseId) return;
          await runMutation(
            () => requestConsentClarification(caseId, msg),
            "Consent clarification request dispatched."
          );
        }}
        onUploadFile={async (file) => {
          if (!caseId) return;
          setIsMutating(true);
          try {
            await uploadSupportingDocument(caseId, file);
            await loadPermissions();
            setFeedback({
              tone: "success",
              message: `Uploaded "${file.name}" to case documents.`,
            });
          } catch (error) {
            setFeedback({
              tone: "error",
              message: formatApiErrorMessage(error, "Document upload failed."),
            });
          } finally {
            setIsMutating(false);
          }
        }}
      />

      <PermissionsReviewBar
        hasCase={Boolean(caseId)}
        isBusy={isMutating || isLoadingPerm}
        planApproved={permData?.planApproved ?? false}
        canApprovePlan={permData?.canApprovePlan ?? false}
        canProceedToRouting={permData?.canProceedToRouting ?? false}
        blockingReasons={permData?.blockingReasons ?? []}
        feedback={feedback}
        onDismissFeedback={() => setFeedback(null)}
        onReviewPlan={() => {
          if (!caseId) return;
          void runMutation(
            () => evaluatePermissionsPlan(caseId),
            "Sharing plan evaluation refreshed from backend."
          );
        }}
        onRequestConsent={() => setConfirmAction("request_consent")}
        onSaveChanges={() => {
          if (!caseId || !selectedDepartment) {
            setFeedback({
              tone: "warning",
              message:
                "Select a department with verified permissions before saving a scoped referral note.",
            });
            return;
          }
          void runMutation(
            () =>
              saveDepartmentReferralNote(
                caseId,
                selectedDepartment.departmentId,
                noteDraft
              ),
            "Scoped referral note saved."
          );
        }}
        onApprovePlan={() => setConfirmAction("approve_plan")}
        onContinueRouting={() => {
          if (caseId && permData?.canProceedToRouting) {
            router.push(buildEngineRoute("routing", caseId));
          }
        }}
      />

      <ConfirmationDialog
        open={confirmAction === "request_consent"}
        title="Request student consent?"
        description="This dispatches a permission request to the student so they can directly review and authorize departmental disclosure scopes. Coordinators cannot grant consent on the student's behalf."
        confirmLabel="Send Consent Request"
        isSubmitting={isMutating}
        onCancel={() => setConfirmAction(null)}
        onConfirm={() => {
          if (!caseId) return;
          void runMutation(
            () => requestStudentConsent(caseId),
            "Student consent request recorded."
          );
        }}
      />

      <ConfirmationDialog
        open={confirmAction === "approve_plan"}
        title="Approve permission plan?"
        description="Confirm that student consent records and required document verifications are complete and that each department's communication preview contains only permitted fields."
        confirmLabel="Confirm & Approve Plan"
        isSubmitting={isMutating}
        onCancel={() => setConfirmAction(null)}
        onConfirm={() => {
          if (!caseId) return;
          void runMutation(
            () => approvePermissionsPlan(caseId),
            "Permission plan approved. Routing is now unlocked."
          );
        }}
      />
    </>
  );
}
