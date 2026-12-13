import { apiRequest } from "@/services/api/client";
import type {
  AgentActivityStep,
  BackendCaseResponse,
  BackendClarificationRecord,
  BackendReviewedPayload,
  CaseDocumentItem,
  CaseRecord,
  CaseSummaryListItem,
  ClarificationTask,
  EmailDispatchRecord,
  FollowThroughWorkspaceData,
  PermissionsWorkspaceData,
  ResolutionReportDraft,
  RoutingWorkspaceData,
  SupportPlanTask,
} from "@/types/case";

export interface CreateCasePayload {
  query: string;
  idempotency_key?: string;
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
      return "Approved for Permissions";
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
    : "Review extracted summary, facts, and deadlines, then approve to continue to Permissions.";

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
        ? `Approved for Stage 2 (${dto.approved_by ?? "coordinator"}).`
        : "Human verification is mandatory before proceeding to Permissions.",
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
      '"Continue to Permissions" remains locked until the structured case is reviewed and approved.'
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

// --- Stage 2: Permissions & Consent ---

export async function fetchPermissionsWorkspace(
  caseId: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions`,
    { method: "GET", signal }
  );
}

export async function evaluatePermissionsPlan(
  caseId: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/evaluate`,
    { method: "POST", body: {}, signal }
  );
}

export async function requestStudentConsent(
  caseId: string,
  departmentIds?: string[],
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/request-consent`,
    { method: "POST", body: { departmentIds }, signal }
  );
}

export async function requestConsentClarification(
  caseId: string,
  message: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/clarifications`,
    { method: "POST", body: { message }, signal }
  );
}

export async function requestDocumentFromStudent(
  caseId: string,
  documentTitle: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/document-requests`,
    { method: "POST", body: { documentTitle }, signal }
  );
}

export async function saveDepartmentReferralNote(
  caseId: string,
  departmentId: string,
  coordinatorReferralNote: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/notes`,
    {
      method: "PATCH",
      body: { departmentId, coordinatorReferralNote },
      signal,
    }
  );
}

export async function uploadSupportingDocument(
  caseId: string,
  file: File,
  signal?: AbortSignal
): Promise<CaseDocumentItem> {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest<CaseDocumentItem>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/documents`,
    {
      method: "POST",
      body: formData,
      isFormData: true,
      signal,
      timeoutMs: 30000,
    }
  );
}

export async function approvePermissionsPlan(
  caseId: string,
  signal?: AbortSignal
): Promise<PermissionsWorkspaceData> {
  return apiRequest<PermissionsWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/permissions/approve`,
    { method: "POST", body: {}, signal }
  );
}

// --- Stage 3: Intelligent Multi-Team Routing ---

export async function fetchRoutingWorkspace(
  caseId: string,
  signal?: AbortSignal
): Promise<RoutingWorkspaceData> {
  return apiRequest<RoutingWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/routing`,
    { method: "GET", signal }
  );
}

export async function generateRoutingPlan(
  caseId: string,
  signal?: AbortSignal
): Promise<RoutingWorkspaceData> {
  return apiRequest<RoutingWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/routing/generate`,
    { method: "POST", body: {}, signal, timeoutMs: 30000 }
  );
}

export async function saveRoutingPlanDraft(
  caseId: string,
  planTasks: SupportPlanTask[],
  signal?: AbortSignal
): Promise<RoutingWorkspaceData> {
  return apiRequest<RoutingWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/routing/plan`,
    { method: "PATCH", body: { planTasks }, signal }
  );
}

export async function approveRoutingPlan(
  caseId: string,
  signal?: AbortSignal
): Promise<RoutingWorkspaceData> {
  return apiRequest<RoutingWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/routing/approve`,
    { method: "POST", body: {}, signal }
  );
}

// --- Stage 4: Follow-Through & Resolution ---

export async function fetchFollowThroughWorkspace(
  caseId: string,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through`,
    { method: "GET", signal }
  );
}

export async function sendDepartmentReferral(
  caseId: string,
  handoffId: string,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/handoffs/${encodeURIComponent(handoffId)}/send`,
    { method: "POST", body: {}, signal }
  );
}

export async function sendHandoffFollowUp(
  caseId: string,
  handoffId: string,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/handoffs/${encodeURIComponent(handoffId)}/follow-up`,
    { method: "POST", body: {}, signal }
  );
}

export async function approveAlternativeRoutingProposal(
  caseId: string,
  handoffId: string,
  proposalId: string,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/handoffs/${encodeURIComponent(handoffId)}/alternative-routing`,
    { method: "POST", body: { proposalId }, signal }
  );
}

export async function sendCommunicationEmail(
  caseId: string,
  emailId: string,
  signal?: AbortSignal
): Promise<EmailDispatchRecord> {
  return apiRequest<EmailDispatchRecord>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/emails/${encodeURIComponent(emailId)}/send`,
    { method: "POST", body: {}, signal }
  );
}

export async function updateResolutionReportDraft(
  caseId: string,
  draft: Partial<ResolutionReportDraft>,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/resolution-report`,
    { method: "PATCH", body: draft, signal }
  );
}

export async function approveCaseClosure(
  caseId: string,
  outcomeNotes: string,
  signal?: AbortSignal
): Promise<FollowThroughWorkspaceData> {
  return apiRequest<FollowThroughWorkspaceData>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/follow-through/close`,
    { method: "POST", body: { outcomeNotes }, signal }
  );
}
