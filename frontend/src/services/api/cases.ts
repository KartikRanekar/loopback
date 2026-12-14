import { apiRequest } from "@/services/api/client";
import type {
  AgentActivityStep,
  BackendCaseResponse,
  BackendClarificationRecord,
  BackendReviewedPayload,
  CaseRecord,
  CaseSummaryListItem,
  ClarificationTask,
} from "@/types/case";

export interface CreateCasePayload {
  query: string;
  idempotency_key?: string;
  student_email?: string;
}

export interface CreateCaseResponse {
  caseId: string;
  statusLabel?: string;
  record: CaseRecord;
}

export interface ClarificationRequestPayload {
  questions: string[];
  coordinatorNote?: string;
}

function mapBackendStatusLabel(status: string): string {
  switch (status) {
    case "extracted":
      return "Review required";
    case "in_review":
      return "In review";
    case "awaiting_clarification":
      return "Awaiting clarification";
    case "approved_for_feature_02":
      return "Ready for support";
    default:
      return status.replace(/_/g, " ");
  }
}

export function mapBackendCaseToRecord(dto: BackendCaseResponse): CaseRecord {
  const effective = dto.reviewed_data ?? dto.extracted_data;
  const hasReviewed = dto.reviewed_data !== null;
  const isApproved = dto.status === "approved_for_feature_02";

  const supportRequirements = effective.support_requirements
    .map((item) => `• ${item.requirement} ("${item.evidence_quote}")`)
    .join("\n");

  const confirmedFacts = effective.confirmed_facts
    .map((item) => `• ${item.fact} ("${item.evidence_quote}")`)
    .join("\n");

  const relevantDeadlines = effective.relevant_deadlines
    .map((item) => {
      const normalized = item.normalized_date
        ? ` → ${item.normalized_date}`
        : " (date unnormalized)";
      return `• ${item.original_deadline_wording}${normalized} ("${item.evidence_quote}")`;
    })
    .join("\n");

  const unresolvedMissing = effective.missing_information.filter(
    (item) => !item.resolved
  );
  const unresolvedBlocking = effective.missing_information.filter(
    (item) => item.blocking_for_approval && !item.resolved
  );

  const missingInformationSummary =
    unresolvedMissing.length > 0
      ? unresolvedMissing
          .map(
            (item) =>
              `• ${item.information_needed}: ${item.why_needed}${
                item.blocking_for_approval ? " [Blocking]" : ""
              }`
          )
          .join("\n")
      : "";

  const verificationRequiredSummary = isApproved
    ? `Approved by ${dto.approved_by ?? "coordinator"} on ${dto.approved_at ?? "record"}.`
    : unresolvedBlocking.length > 0
    ? `${unresolvedBlocking.length} blocking item(s) must be resolved before approval.`
    : "Review extracted summary, facts, and deadlines, then approve so support can be chosen.";

  const extractionEvidence: string[] = [];
  for (const item of effective.confirmed_facts) {
    extractionEvidence.push(`Fact: "${item.evidence_quote}"`);
  }
  for (const item of effective.support_requirements) {
    extractionEvidence.push(`Requirement: "${item.evidence_quote}"`);
  }
  for (const item of effective.relevant_deadlines) {
    extractionEvidence.push(`Deadline: "${item.evidence_quote}"`);
  }

  const clarificationTasks: ClarificationTask[] = effective.missing_information.map(
    (item, idx) => ({
      id: `missing-${idx}`,
      fieldLabel: item.information_needed,
      reason: item.why_needed,
      status: item.resolved
        ? "verified"
        : dto.status === "awaiting_clarification"
        ? "clarification_requested"
        : "missing",
      coordinatorNote: item.resolution_note ?? item.clarification_question,
      blockingForApproval: item.blocking_for_approval,
    })
  );

  const eventTypes = new Set(dto.activities.map((a) => a.event_type));
  const agentSteps: AgentActivityStep[] = [
    {
      id: "received",
      label: "Query received",
      description: "Original student concern stored immutably.",
      status: eventTypes.has("case_created") ? "completed" : "pending",
    },
    {
      id: "extracted",
      label: "Information extracted",
      description: `Extracted with ${dto.model_provider}/${dto.model_name} (${dto.prompt_version}).`,
      status: eventTypes.has("extraction_completed") ? "completed" : "pending",
    },
    {
      id: "structured",
      label: "Structured case generated",
      description: hasReviewed
        ? "Coordinator draft saved separately from original extraction."
        : "Evidence-grounded case fields populated.",
      status: "completed",
    },
    {
      id: "review",
      label: "Coordinator review required",
      description: isApproved
        ? `Approved (${dto.approved_by ?? "coordinator"}).`
        : "Human verification is mandatory before support can be chosen.",
      status: isApproved
        ? "completed"
        : unresolvedBlocking.length > 0
        ? "blocked"
        : "in_progress",
    },
  ];

  const blockingReasons: string[] = [];
  if (unresolvedBlocking.length > 0) {
    blockingReasons.push(
      `Resolve ${unresolvedBlocking.length} blocking missing-information item(s) before approving.`
    );
  } else if (!isApproved) {
    blockingReasons.push(
      "Review and approve the structured case to continue to Choose Your Support."
    );
  }

  return {
    caseId: dto.id,
    statusLabel: mapBackendStatusLabel(dto.status),
    currentStage: isApproved ? "permissions" : "intake",
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    originalQuery: dto.original_query,
    workingQuery: dto.original_query,
    isAmended: hasReviewed,
    backendCase: dto,
    intake: {
      problemSummary: effective.problem_summary,
      problemSummaryOrigin: isApproved || hasReviewed
        ? "coordinator_verified"
        : "ai_interpretation",
      supportRequirements,
      supportRequirementsOrigin: isApproved || hasReviewed
        ? "coordinator_verified"
        : "ai_interpretation",
      confirmedFacts,
      confirmedFactsOrigin: isApproved || hasReviewed
        ? "coordinator_verified"
        : "student_stated",
      relevantDeadlines,
      missingInformationSummary,
      verificationRequiredSummary,
      extractionEvidence,
      agentStatus: isApproved ? "Approved" : "Review required",
      agentSteps,
      clarificationTasks,
      coordinatorApproved: isApproved,
      canProceedToPermissions: isApproved,
      blockingReasons,
    },
  };
}

export async function listCases(
  signal?: AbortSignal
): Promise<CaseSummaryListItem[]> {
  return apiRequest<CaseSummaryListItem[]>("/api/v1/cases", {
    method: "GET",
    signal,
  });
}

export async function createCase(
  payload: CreateCasePayload,
  signal?: AbortSignal
): Promise<CreateCaseResponse> {
  const dto = await apiRequest<BackendCaseResponse>("/api/v1/intake", {
    method: "POST",
    body: payload,
    signal,
    timeoutMs: 45000,
  });
  const record = mapBackendCaseToRecord(dto);
  return {
    caseId: dto.id,
    statusLabel: record.statusLabel,
    record,
  };
}

export async function fetchCaseById(
  caseId: string,
  signal?: AbortSignal
): Promise<CaseRecord> {
  const dto = await apiRequest<BackendCaseResponse>(
    `/api/v1/cases/${encodeURIComponent(caseId)}`,
    {
      method: "GET",
      signal,
    }
  );
  return mapBackendCaseToRecord(dto);
}

export async function saveCaseReview(
  caseId: string,
  payload: BackendReviewedPayload,
  signal?: AbortSignal
): Promise<CaseRecord> {
  const dto = await apiRequest<BackendCaseResponse>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/review`,
    {
      method: "PATCH",
      body: payload,
      signal,
    }
  );
  return mapBackendCaseToRecord(dto);
}

export async function requestIntakeClarification(
  caseId: string,
  payload: ClarificationRequestPayload,
  signal?: AbortSignal
): Promise<BackendClarificationRecord> {
  return apiRequest<BackendClarificationRecord>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/clarification-requests`,
    {
      method: "POST",
      body: {
        questions: payload.questions,
        coordinator_note: payload.coordinatorNote ?? null,
      },
      signal,
    }
  );
}

export async function approveIntakeCase(
  caseId: string,
  options?: {
    approvalNote?: string;
    bearerToken?: string;
    devCoordinatorId?: string;
  },
  signal?: AbortSignal
): Promise<CaseRecord> {
  const headers: Record<string, string> = {};
  if (options?.bearerToken?.trim()) {
    headers["Authorization"] = `Bearer ${options.bearerToken.trim()}`;
  }
  if (options?.devCoordinatorId?.trim()) {
    headers["X-Dev-Coordinator-Id"] = options.devCoordinatorId.trim();
  }

  const dto = await apiRequest<BackendCaseResponse>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/approve`,
    {
      method: "POST",
      headers,
      body: options?.approvalNote?.trim()
        ? { approval_note: options.approvalNote.trim() }
        : {},
      signal,
    }
  );
  return mapBackendCaseToRecord(dto);
}
