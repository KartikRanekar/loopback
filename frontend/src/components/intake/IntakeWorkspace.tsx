"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CaseStateNotice } from "@/components/layout/CaseStateNotice";
import { useEngineHelpPanel } from "@/components/layout/EngineShell";
import { HelpGuidanceCallout } from "@/components/layout/HelpGuidanceCallout";
import { StudentContactCard } from "@/components/intake/StudentContactCard";
import { StageStepper } from "@/components/layout/StageStepper";
import { ConfirmationDialog } from "@/components/shared/ConfirmationDialog";
import type { BannerTone } from "@/components/shared/FeedbackBanner";
import { ClarificationTasksPanel } from "@/components/intake/ClarificationTasksPanel";
import { IntakeAgentActivity } from "@/components/intake/IntakeAgentActivity";
import { IntakeReviewBar } from "@/components/intake/IntakeReviewBar";
import { OriginalQueryPanel } from "@/components/intake/OriginalQueryPanel";
import {
  type EditableIntakeField,
  StructuredCasePanel,
  type StructuredDraftValues,
} from "@/components/intake/StructuredCasePanel";
import { useCaseContext } from "@/context/CaseContext";
import {
  approveIntakeCase,
  createCase,
  requestIntakeClarification,
  saveCaseReview,
} from "@/services/api/cases";
import { formatApiErrorMessage } from "@/services/api/client";
import type {
  BackendCaseResponse,
  BackendConfirmedFactItem,
  BackendRelevantDeadlineItem,
  BackendReviewedPayload,
  BackendSupportRequirementItem,
} from "@/types/case";
import { buildEngineRoute } from "@/utils/caseUrl";

const EMPTY_DRAFT: StructuredDraftValues = {
  problemSummary: "",
  supportRequirements: "",
  confirmedFacts: "",
  relevantDeadlines: "",
};

function parseEditedLines(
  rawText: string,
  fallbackQuote: string
): Array<{ text: string; quote: string }> {
  return rawText
    .split("\n")
    .map((line) => line.replace(/^•\s*/, "").trim())
    .filter(Boolean)
    .map((line) => {
      const match = line.match(/^(.*?)\s*\("(.*)"\)$/);
      if (match) {
        return { text: match[1].trim(), quote: match[2].trim() || fallbackQuote };
      }
      return { text: line, quote: fallbackQuote };
    });
}

function buildReviewPayloadFromDraft(
  backendCase: BackendCaseResponse,
  caseIntakeDefaults: {
    supportRequirements: string;
    confirmedFacts: string;
    relevantDeadlines: string;
  },
  draftValues: StructuredDraftValues,
  overrideMissing?: BackendReviewedPayload["missing_information"]
): BackendReviewedPayload {
  const base = backendCase.reviewed_data ?? backendCase.extracted_data;
  const fallbackQuote = "Coordinator-reviewed entry";

  let supportReqs: BackendSupportRequirementItem[] = base.support_requirements;
  if (draftValues.supportRequirements !== caseIntakeDefaults.supportRequirements) {
    supportReqs = parseEditedLines(
      draftValues.supportRequirements,
      fallbackQuote
    ).map((item) => ({
      requirement: item.text,
      evidence_quote: item.quote,
    }));
  }

  let confirmedFacts: BackendConfirmedFactItem[] = base.confirmed_facts;
  if (draftValues.confirmedFacts !== caseIntakeDefaults.confirmedFacts) {
    confirmedFacts = parseEditedLines(
      draftValues.confirmedFacts,
      fallbackQuote
    ).map((item) => ({
      fact: item.text,
      evidence_quote: item.quote,
    }));
  }

  let deadlines: BackendRelevantDeadlineItem[] = base.relevant_deadlines;
  if (draftValues.relevantDeadlines !== caseIntakeDefaults.relevantDeadlines) {
    deadlines = parseEditedLines(
      draftValues.relevantDeadlines,
      fallbackQuote
    ).map((item) => {
      const isoMatch = item.text.match(/^(.*?)\s*→\s*(\d{4}-\d{2}-\d{2})$/);
      if (isoMatch) {
        return {
          original_deadline_wording: isoMatch[1].trim(),
          normalized_date: isoMatch[2],
          evidence_quote: item.quote,
        };
      }
      const cleanedWording = item.text
        .replace(/\s*\(date unnormalized\)$/, "")
        .trim();
      return {
        original_deadline_wording: cleanedWording,
        normalized_date: null,
        evidence_quote: item.quote,
      };
    });
  }

  const missingInfo =
    overrideMissing ??
    base.missing_information.map((item) => ({
      ...item,
      resolved: Boolean((item as { resolved?: boolean }).resolved),
      resolution_note:
        (item as { resolution_note?: string | null }).resolution_note ?? null,
    }));

  return {
    problem_summary:
      draftValues.problemSummary.trim() || base.problem_summary,
    support_requirements: supportReqs,
    confirmed_facts: confirmedFacts,
    relevant_deadlines: deadlines,
    missing_information: missingInfo,
    coordinator_notes: backendCase.reviewed_data?.coordinator_notes ?? null,
  };
}

export function IntakeWorkspace() {
  const router = useRouter();
  const { helpOpen, setHelpOpen } = useEngineHelpPanel();
  const {
    caseId,
    caseRecord,
    isLoadingCase,
    caseError,
    refreshCase,
    selectCaseId,
    setCaseRecordFromMutation,
  } = useCaseContext();

  const [workingQuery, setWorkingQuery] = useState("");
  const [draftValues, setDraftValues] = useState<StructuredDraftValues>(EMPTY_DRAFT);
  const [editingField, setEditingField] = useState<EditableIntakeField | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [actionFeedback, setActionFeedback] = useState<{
    tone: BannerTone;
    message: string;
  } | null>(null);
  const [approveConfirmOpen, setApproveConfirmOpen] = useState(false);
  const [coordinatorBearerToken, setCoordinatorBearerToken] = useState("");
  const [approvalNote, setApprovalNote] = useState("");

  useEffect(() => {
    if (caseRecord) {
      setWorkingQuery(caseRecord.workingQuery ?? caseRecord.originalQuery ?? "");
      setDraftValues({
        problemSummary: caseRecord.intake.problemSummary ?? "",
        supportRequirements: caseRecord.intake.supportRequirements ?? "",
        confirmedFacts: caseRecord.intake.confirmedFacts ?? "",
        relevantDeadlines: caseRecord.intake.relevantDeadlines ?? "",
      });
      setEditingField(null);
    } else if (!caseId) {
      setWorkingQuery("");
      setDraftValues(EMPTY_DRAFT);
      setEditingField(null);
    }
  }, [caseRecord, caseId]);

  const handleRunAnalysis = async () => {
    const trimmed = workingQuery.trim();
    if (!trimmed || isAnalyzing || isMutating) return;

    setQueryError(null);
    setActionFeedback(null);
    setIsAnalyzing(true);

    try {
      const created = await createCase({ query: trimmed });
      if (!created?.caseId) {
        throw new Error(
          "Case creation response did not include a case identifier."
        );
      }
      router.push(buildEngineRoute("intake", created.caseId));
    } catch (error) {
      setQueryError(
        formatApiErrorMessage(
          error,
          "Unable to reach the case intake service. Your text is preserved—retry when the backend API is connected."
        )
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!caseRecord?.backendCase || isMutating) return;
    setIsMutating(true);
    setActionFeedback(null);

    try {
      const reviewPayload = buildReviewPayloadFromDraft(
        caseRecord.backendCase,
        caseRecord.intake,
        draftValues
      );
      const updated = await saveCaseReview(caseRecord.caseId, reviewPayload);
      setCaseRecordFromMutation(updated);
      setEditingField(null);
      setActionFeedback({
        tone: "success",
        message:
          "Coordinator review draft saved separately from original AI extraction.",
      });
    } catch (error) {
      setActionFeedback({
        tone: "error",
        message: formatApiErrorMessage(error, "Failed to save draft."),
      });
    } finally {
      setIsMutating(false);
    }
  };

  const handleRequestClarification = async (message: string) => {
    if (!caseRecord || isMutating) return;
    setIsMutating(true);
    setActionFeedback(null);

    try {
      await requestIntakeClarification(caseRecord.caseId, {
        questions: [message],
      });
      await refreshCase();
      setActionFeedback({
        tone: "success",
        message:
          "Clarification request recorded in database (no email was sent).",
      });
    } catch (error) {
      setActionFeedback({
        tone: "error",
        message: formatApiErrorMessage(
          error,
          "Failed to record clarification request."
        ),
      });
    } finally {
      setIsMutating(false);
    }
  };

  const handleVerifyTask = async (taskId: string, note: string) => {
    if (!caseRecord?.backendCase || isMutating) return;
    const index = Number(taskId.replace("missing-", ""));
    if (Number.isNaN(index)) return;

    setIsMutating(true);
    setActionFeedback(null);

    try {
      const base =
        caseRecord.backendCase.reviewed_data ??
        caseRecord.backendCase.extracted_data;
      const updatedMissing = base.missing_information.map((item, idx) =>
        idx === index
          ? {
              ...item,
              resolved: true,
              resolution_note: note.trim() || "Verified by coordinator",
            }
          : {
              ...item,
              resolved: Boolean((item as { resolved?: boolean }).resolved),
              resolution_note:
                (item as { resolution_note?: string | null }).resolution_note ??
                null,
            }
      );

      const reviewPayload = buildReviewPayloadFromDraft(
        caseRecord.backendCase,
        caseRecord.intake,
        draftValues,
        updatedMissing
      );
      const updated = await saveCaseReview(caseRecord.caseId, reviewPayload);
      setCaseRecordFromMutation(updated);
      setActionFeedback({
        tone: "success",
        message: "Clarification item marked resolved in coordinator review.",
      });
    } catch (error) {
      setActionFeedback({
        tone: "error",
        message: formatApiErrorMessage(
          error,
          "Failed to update clarification task."
        ),
      });
    } finally {
      setIsMutating(false);
    }
  };

  const handleApproveCaseConfirm = async () => {
    if (!caseRecord || isMutating) return;
    setIsMutating(true);
    setActionFeedback(null);

    try {
      const updated = await approveIntakeCase(caseRecord.caseId, {
        approvalNote,
        bearerToken: coordinatorBearerToken,
      });
      setCaseRecordFromMutation(updated);
      setApproveConfirmOpen(false);
      setApprovalNote("");
      setActionFeedback({
        tone: "success",
        message: "Structured case approved. You can continue to Choose Your Support.",
      });
    } catch (error) {
      setApproveConfirmOpen(false);
      setActionFeedback({
        tone: "error",
        message: formatApiErrorMessage(
          error,
          "Unable to approve structured case."
        ),
      });
    } finally {
      setIsMutating(false);
    }
  };

  const hasValidCase = Boolean(caseRecord);

  return (
    <>
      <section className="flex flex-col gap-gutter-lg border-b border-outline-variant pb-gutter-xl">
        <div className="flex flex-col gap-gutter-xs max-w-2xl">
          <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            Understand the request.
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            Turn the student&apos;s story into a clear, structured support case before
            taking action.
          </p>
        </div>

        <StageStepper currentStage="intake" caseId={caseId} />
      </section>

      <HelpGuidanceCallout
        open={helpOpen}
        icon="info"
        title="Coordinator verification rules"
        body="Facts explicitly stated by the student are separated from AI-extracted interpretations. Review all interpretations, resolve or flag missing information, and approve the structured case before continuing to Choose Your Support."
        onClose={() => setHelpOpen(false)}
      />

      <CaseStateNotice
        caseId={caseId}
        isLoading={isLoadingCase}
        error={caseError}
        onRetry={() => void refreshCase()}
        onClearCase={() => selectCaseId(null)}
      />

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-xl items-start">
        <div className="xl:col-span-5 flex flex-col gap-gutter-lg">
          <OriginalQueryPanel
            hasCase={hasValidCase}
            originalQuery={caseRecord?.originalQuery ?? ""}
            workingQuery={workingQuery}
            onWorkingQueryChange={(next) => {
              setWorkingQuery(next);
              if (queryError) setQueryError(null);
            }}
            isAnalyzing={isAnalyzing}
            errorMessage={queryError}
            onDismissError={() => setQueryError(null)}
            onRunAnalysis={() => void handleRunAnalysis()}
            onRevertToOriginal={() => {
              if (caseRecord) {
                setWorkingQuery(caseRecord.originalQuery ?? "");
              }
            }}
          />

          <IntakeAgentActivity
            statusLabel={
              isAnalyzing
                ? "Processing"
                : queryError
                ? "Error"
                : caseRecord?.intake.agentStatus ?? "Idle"
            }
            steps={caseRecord?.intake.agentSteps ?? []}
            extractionEvidence={caseRecord?.intake.extractionEvidence ?? []}
          />
        </div>

        <div className="xl:col-span-7 flex flex-col gap-gutter-lg">
          <StructuredCasePanel
            hasCase={hasValidCase}
            isLoading={isLoadingCase || isAnalyzing}
            draftValues={draftValues}
            editingField={editingField}
            onToggleEditField={setEditingField}
            onChangeField={(field, val) =>
              setDraftValues((prev) => ({ ...prev, [field]: val }))
            }
            problemSummaryOrigin={caseRecord?.intake.problemSummaryOrigin}
            supportRequirementsOrigin={caseRecord?.intake.supportRequirementsOrigin}
            confirmedFactsOrigin={caseRecord?.intake.confirmedFactsOrigin}
            missingInformationSummary={caseRecord?.intake.missingInformationSummary}
            verificationRequiredSummary={
              caseRecord?.intake.verificationRequiredSummary
            }
          />

          <ClarificationTasksPanel
            tasks={caseRecord?.intake.clarificationTasks ?? []}
            isSubmitting={isMutating}
            onVerifyTask={(taskId, note) => void handleVerifyTask(taskId, note)}
            onRequestTaskClarification={(_taskId, msg) =>
              void handleRequestClarification(msg)
            }
          />
        </div>
      </div>

      {caseRecord ? <StudentContactCard caseId={caseRecord.caseId} /> : null}

      <IntakeReviewBar
        hasCase={hasValidCase}
        isBusy={isMutating || isAnalyzing}
        coordinatorApproved={caseRecord?.intake.coordinatorApproved ?? false}
        canProceedToPermissions={
          caseRecord?.intake.canProceedToPermissions ?? false
        }
        blockingReasons={caseRecord?.intake.blockingReasons ?? []}
        feedback={actionFeedback}
        onDismissFeedback={() => setActionFeedback(null)}
        onEditSummary={() => setEditingField("problemSummary")}
        onRequestClarification={(msg) => handleRequestClarification(msg)}
        onSaveDraft={() => void handleSaveDraft()}
        onApproveCase={() => setApproveConfirmOpen(true)}
        onContinuePermissions={() => {
          if (caseRecord?.intake.canProceedToPermissions) {
            router.push(buildEngineRoute("permissions", caseRecord.caseId));
          }
        }}
      />

      <ConfirmationDialog
        open={approveConfirmOpen}
        title="Approve structured case?"
        description="Confirm that you have reviewed the student-stated facts, verified AI-extracted interpretations, and addressed any blocking clarification requirements before support can be chosen."
        confirmLabel="Confirm & Approve Case"
        isSubmitting={isMutating}
        onCancel={() => setApproveConfirmOpen(false)}
        onConfirm={() => void handleApproveCaseConfirm()}
      >
        <div className="flex flex-col gap-gutter-sm">
          <div className="flex flex-col gap-1">
            <label
              htmlFor="coordinator-bearer-token"
              className="font-label text-label-sm text-on-surface"
            >
              Coordinator Bearer Token (required unless dev opt-in is enabled)
            </label>
            <input
              id="coordinator-bearer-token"
              type="password"
              value={coordinatorBearerToken}
              onChange={(e) => setCoordinatorBearerToken(e.target.value)}
              placeholder="Enter coordinator bearer token if configured..."
              className="w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label
              htmlFor="coordinator-approval-note"
              className="font-label text-label-sm text-on-surface"
            >
              Approval note (optional)
            </label>
            <input
              id="coordinator-approval-note"
              type="text"
              value={approvalNote}
              onChange={(e) => setApprovalNote(e.target.value)}
              placeholder="Optional verification note..."
              className="w-full rounded-md border border-outline-variant bg-surface px-3 py-2 font-body text-body-sm text-on-surface focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
        </div>
      </ConfirmationDialog>
    </>
  );
}
