"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CaseStateNotice } from "@/components/layout/CaseStateNotice";
import { useEngineHelpPanel } from "@/components/layout/EngineShell";
import { HelpGuidanceCallout } from "@/components/layout/HelpGuidanceCallout";
import { StageStepper } from "@/components/layout/StageStepper";
import { DepartmentInspector } from "@/components/routing/DepartmentInspector";
import { RecommendationsAndEvidence } from "@/components/routing/RecommendationsAndEvidence";
import { RoutingSummaryStrip } from "@/components/routing/RoutingSummaryStrip";
import { SupportPlanEditor } from "@/components/routing/SupportPlanEditor";
import { SupportRoadmapCanvas } from "@/components/routing/SupportRoadmapCanvas";
import { ConfirmationDialog } from "@/components/shared/ConfirmationDialog";
import { FeedbackBanner, type BannerTone } from "@/components/shared/FeedbackBanner";
import { useCaseContext } from "@/context/CaseContext";
import {
  approveRoutingPlan,
  fetchRoutingWorkspace,
  generateRoutingPlan,
  saveRoutingPlanDraft,
} from "@/services/api/cases";
import { formatApiErrorMessage, isAbortError } from "@/services/api/client";
import type { RoutingWorkspaceData, SupportPlanTask } from "@/types/case";
import { buildEngineRoute } from "@/utils/caseUrl";

export function RoutingWorkspace() {
  const router = useRouter();
  const { helpOpen, setHelpOpen } = useEngineHelpPanel();
  const {
    caseId,
    isLoadingCase,
    caseError,
    refreshCase,
    selectCaseId,
  } = useCaseContext();

  const [routingData, setRoutingData] = useState<RoutingWorkspaceData | null>(
    null
  );
  const [routingError, setRoutingError] = useState<string | null>(null);
  const [isLoadingRouting, setIsLoadingRouting] = useState(false);
  const [isMutating, setIsMutating] = useState(false);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [highlightSchema, setHighlightSchema] = useState(false);
  const [draftTasks, setDraftTasks] = useState<SupportPlanTask[]>([]);
  const [feedback, setFeedback] = useState<{
    tone: BannerTone;
    message: string;
  } | null>(null);
  const [approveDialogOpen, setApproveDialogOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);

  const loadRouting = useCallback(async () => {
    abortRef.current?.abort();
    if (!caseId) {
      setRoutingData(null);
      setRoutingError(null);
      setDraftTasks([]);
      setSelectedNodeId(null);
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoadingRouting(true);
    setRoutingError(null);

    try {
      const data = await fetchRoutingWorkspace(caseId, controller.signal);
      if (!controller.signal.aborted) {
        setRoutingData(data);
        setDraftTasks(data.planTasks ?? []);
        setSelectedNodeId((prev) => {
          if (prev && data.nodes.some((n) => n.id === prev)) return prev;
          return data.nodes[0]?.id ?? null;
        });
      }
    } catch (error) {
      if (isAbortError(error)) return;
      if (!controller.signal.aborted) {
        setRoutingData(null);
        setDraftTasks([]);
        setRoutingError(
          formatApiErrorMessage(error, "Routing workspace endpoint is unavailable.")
        );
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoadingRouting(false);
      }
    }
  }, [caseId]);

  useEffect(() => {
    void loadRouting();
    return () => {
      abortRef.current?.abort();
    };
  }, [loadRouting]);

  const selectedNode = useMemo(() => {
    if (!routingData || !selectedNodeId) return null;
    return routingData.nodes.find((n) => n.id === selectedNodeId) ?? null;
  }, [routingData, selectedNodeId]);

  const runMutation = async (
    action: () => Promise<RoutingWorkspaceData>,
    successMsg: string
  ) => {
    if (isMutating) return;
    setIsMutating(true);
    setFeedback(null);
    try {
      const updated = await action();
      setRoutingData(updated);
      setDraftTasks(updated.planTasks ?? []);
      setFeedback({ tone: "success", message: successMsg });
      void refreshCase();
    } catch (error) {
      setFeedback({
        tone: "error",
        message: formatApiErrorMessage(error, "Routing operation failed."),
      });
    } finally {
      setIsMutating(false);
      setApproveDialogOpen(false);
    }
  };

  return (
    <>
      <section className="flex flex-col gap-gutter-lg border-b border-outline-variant pb-gutter-xl">
        <div className="flex flex-col gap-gutter-xs max-w-3xl">
          <h1 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface text-balance">
            Connect the right people.
          </h1>
          <p className="font-body text-body-md text-on-surface-variant text-pretty">
            LOOPBACK identifies the departments that can contribute to resolving this
            case and organizes their responsibilities into one support plan.
          </p>
        </div>

        <StageStepper currentStage="routing" caseId={caseId} />
      </section>

      <HelpGuidanceCallout
        open={helpOpen}
        icon="alt_route"
        title="How intelligent multi-team routing works"
        body="Recommendations are derived from verified support requirements, approved sharing boundaries, and retrieved institutional service-directory policies. Select any roadmap node to inspect its full rationale before approving."
        onClose={() => setHelpOpen(false)}
      />

      <CaseStateNotice
        caseId={caseId}
        isLoading={isLoadingCase}
        error={caseError}
        onRetry={() => {
          void refreshCase();
          void loadRouting();
        }}
        onClearCase={() => selectCaseId(null)}
      />

      {caseId && !caseError && routingError ? (
        <FeedbackBanner
          tone="error"
          message={routingError}
          onRetry={() => void loadRouting()}
        />
      ) : null}

      <RoutingSummaryStrip
        hasCase={Boolean(caseId)}
        summary={routingData?.summary ?? null}
      />

      <section
        aria-labelledby="roadmap-heading"
        className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-lg"
      >
        <header className="flex flex-wrap items-center justify-between gap-gutter-md border-b border-outline-variant pb-gutter-md">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-gutter-sm flex-wrap">
              <h2
                id="roadmap-heading"
                className="font-headline text-headline-md text-on-surface"
              >
                Interactive support roadmap
              </h2>
              <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
                Live sequence canvas
              </span>
            </div>
            <p className="font-body text-body-sm text-on-surface-variant">
              Connects verified support requirements to recommended departments. Select
              any node to inspect rationale, scope, and dependencies.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-xs">
            <span className="px-2.5 py-1 rounded-full bg-primary-container text-on-primary-container font-label text-label-sm">
              Primary
            </span>
            <span className="px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
              Supporting
            </span>
            <span className="px-2.5 py-1 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-sm">
              Conditional
            </span>
            <span className="px-2.5 py-1 rounded-full bg-surface-container-low border border-outline-variant text-on-surface-variant font-label text-label-sm">
              Alternative
            </span>
          </div>
        </header>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-stretch">
          <SupportRoadmapCanvas
            hasCase={Boolean(caseId)}
            nodes={routingData?.nodes ?? []}
            selectedNodeId={selectedNodeId}
            onSelectNode={(id) => {
              setSelectedNodeId(id);
              setHighlightSchema(false);
            }}
            onInspectSchema={() => {
              setHighlightSchema(true);
              document
                .getElementById("department-inspector-drawer")
                ?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            }}
          />
          <DepartmentInspector
            node={selectedNode}
            highlightSchema={highlightSchema}
          />
        </div>
      </section>

      <RecommendationsAndEvidence
        nodes={routingData?.nodes ?? []}
        selectedNodeId={selectedNodeId}
        onSelectNode={setSelectedNodeId}
        consultedSources={routingData?.consultedSources ?? []}
      />

      <SupportPlanEditor
        hasCase={Boolean(caseId)}
        availableNodes={routingData?.nodes ?? []}
        tasks={draftTasks}
        onChangeTasks={setDraftTasks}
      />

      <section
        aria-label="Support plan approval and stage handoff"
        className="bg-surface-container-lowest border border-outline-variant rounded-xl p-gutter-lg md:p-gutter-xl flex flex-col gap-gutter-md"
      >
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-gutter-md">
          <div className="flex flex-col gap-1">
            <h2 className="font-headline text-headline-sm text-on-surface">
              Coordinator approval &amp; handoff
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              {routingData?.blockingReasons.length
                ? routingData.blockingReasons.join(" ")
                : "Coordinator approval is required before any referral is dispatched or Follow-through tracking begins."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-sm">
            <button
              type="button"
              disabled={!caseId || isMutating || isLoadingRouting}
              onClick={() => {
                if (!caseId) return;
                void runMutation(
                  () => generateRoutingPlan(caseId),
                  "Routing recommendations refreshed from institutional directory."
                );
              }}
              title={
                !caseId
                  ? "Load a permission-approved case from Stage 2 before reviewing a routing plan."
                  : undefined
              }
              className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
            >
              Review Complete Plan
            </button>

            <button
              type="button"
              disabled={!caseId || isMutating || isLoadingRouting}
              onClick={() => {
                if (!caseId) return;
                void runMutation(
                  () => saveRoutingPlanDraft(caseId, draftTasks),
                  "Support plan draft saved."
                );
              }}
              title={
                !caseId
                  ? "Load a permission-approved case before saving a draft."
                  : undefined
              }
              className="inline-flex items-center justify-center gap-gutter-xs px-4 py-2.5 rounded-full bg-surface-container-lowest text-primary border border-outline-variant font-label text-label-md hover:bg-primary-container transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
            >
              Save Draft
            </button>

            <button
              type="button"
              disabled={
                !caseId ||
                !(routingData?.canApprovePlan ?? false) ||
                (routingData?.planApproved ?? false) ||
                isMutating
              }
              onClick={() => setApproveDialogOpen(true)}
              title={
                !caseId || !(routingData?.canApprovePlan ?? false)
                  ? "Routing recommendations and permission checks must pass before approval."
                  : undefined
              }
              className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
            >
              <span className="material-symbols-outlined text-body-md" aria-hidden="true">
                check
              </span>
              <span>
                {routingData?.planApproved
                  ? "Support Plan Approved"
                  : "Approve Support Plan"}
              </span>
            </button>

            <button
              type="button"
              disabled={!(routingData?.canProceedToFollowThrough ?? false) || isMutating}
              onClick={() => {
                if (caseId && routingData?.canProceedToFollowThrough) {
                  router.push(buildEngineRoute("follow-through", caseId));
                }
              }}
              title={
                !(routingData?.canProceedToFollowThrough ?? false)
                  ? "Approve the support plan to unlock Follow-through."
                  : undefined
              }
              className="inline-flex items-center justify-center gap-gutter-xs px-5 py-2.5 rounded-full bg-primary text-on-primary font-label text-label-md hover:bg-primary-hover transition-colors duration-state-change disabled:opacity-50 disabled:pointer-events-none"
            >
              <span>Continue to Follow-through</span>
              <span className="material-symbols-outlined text-body-md" aria-hidden="true">
                arrow_forward
              </span>
            </button>
          </div>
        </div>

        {feedback ? (
          <FeedbackBanner
            tone={feedback.tone}
            message={feedback.message}
            onDismiss={() => setFeedback(null)}
          />
        ) : null}
      </section>

      <ConfirmationDialog
        open={approveDialogOpen}
        title="Approve multi-team support plan?"
        description="Confirming this support plan authorizes departmental handoff preparation in Stage 4 according to verified permission boundaries."
        confirmLabel="Confirm & Approve Support Plan"
        isSubmitting={isMutating}
        onCancel={() => setApproveDialogOpen(false)}
        onConfirm={() => {
          if (!caseId) return;
          void runMutation(
            () => approveRoutingPlan(caseId),
            "Support plan approved. You may proceed to Follow-through."
          );
        }}
      />
    </>
  );
}
