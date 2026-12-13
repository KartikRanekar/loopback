export type EngineStage = "intake" | "permissions" | "routing" | "follow-through";

export interface HealthStatus {
  status: string;
  service: string;
  environment: string;
}

export interface CaseSummaryListItem {
  caseId: string;
  title?: string;
  statusLabel: string;
  currentStage: EngineStage;
  updatedAt?: string;
}

export interface AgentActivityStep {
  id: string;
  label: string;
  description?: string;
  status: "idle" | "pending" | "in_progress" | "completed" | "blocked" | "error";
  timestamp?: string;
}

export interface ClarificationTask {
  id: string;
  fieldLabel: string;
  reason: string;
  status: "missing" | "clarification_requested" | "provided" | "verified";
  coordinatorNote?: string;
  sourceSpan?: string;
  blockingForApproval?: boolean;
}

export interface BackendSupportRequirementItem {
  requirement: string;
  evidence_quote: string;
}

export interface BackendConfirmedFactItem {
  fact: string;
  evidence_quote: string;
}

export interface BackendRelevantDeadlineItem {
  original_deadline_wording: string;
  normalized_date: string | null;
  evidence_quote: string;
}

export interface BackendMissingInformationItem {
  information_needed: string;
  why_needed: string;
  clarification_question: string;
  blocking_for_approval: boolean;
  resolved?: boolean;
  resolution_note?: string | null;
}

export interface BackendExtractionPayload {
  is_support_related: boolean;
  input_clarity: "clear" | "partially_clear" | "unclear";
  problem_summary: string;
  support_requirements: BackendSupportRequirementItem[];
  confirmed_facts: BackendConfirmedFactItem[];
  relevant_deadlines: BackendRelevantDeadlineItem[];
  missing_information: BackendMissingInformationItem[];
}

export interface BackendReviewedPayload {
  problem_summary: string;
  support_requirements: BackendSupportRequirementItem[];
  confirmed_facts: BackendConfirmedFactItem[];
  relevant_deadlines: BackendRelevantDeadlineItem[];
  missing_information: BackendMissingInformationItem[];
  coordinator_notes?: string | null;
}

export interface BackendClarificationRecord {
  id: string;
  case_id: string;
  questions: string[];
  coordinator_note: string | null;
  status: string;
  email_sent: boolean;
  created_at: string;
  updated_at: string;
}

export interface BackendCaseActivity {
  id: string;
  case_id: string;
  event_type: string;
  actor_type: string;
  actor_id: string | null;
  event_metadata: Record<string, unknown>;
  created_at: string;
}

export interface BackendCaseResponse {
  id: string;
  original_query: string;
  extracted_data: BackendExtractionPayload;
  reviewed_data: BackendReviewedPayload | null;
  status: string;
  model_provider: string;
  model_name: string;
  prompt_version: string;
  idempotency_key: string | null;
  created_at: string;
  updated_at: string;
  approved_at: string | null;
  approved_by: string | null;
  activities: BackendCaseActivity[];
  clarification_requests: BackendClarificationRecord[];
}

export interface IntakeFieldItem {
  id: string;
  text: string;
  origin: "student_stated" | "ai_interpretation" | "coordinator_verified";
  verified: boolean;
  sourceSpan?: string;
}

export interface CaseRecord {
  caseId: string;
  statusLabel: string;
  currentStage: EngineStage;
  createdAt?: string;
  updatedAt?: string;
  originalQuery: string;
  workingQuery: string;
  isAmended: boolean;
  backendCase?: BackendCaseResponse;
  intake: {
    problemSummary: string;
    problemSummaryOrigin: "ai_interpretation" | "coordinator_verified";
    supportRequirements: string;
    supportRequirementsOrigin: "ai_interpretation" | "coordinator_verified";
    confirmedFacts: string;
    confirmedFactsOrigin: "student_stated" | "coordinator_verified";
    relevantDeadlines: string;
    missingInformationSummary: string;
    verificationRequiredSummary: string;
    extractionEvidence: string[];
    agentStatus: string;
    agentSteps: AgentActivityStep[];
    clarificationTasks: ClarificationTask[];
    coordinatorApproved: boolean;
    canProceedToPermissions: boolean;
    blockingReasons: string[];
  };
}

export type ConsentState =
  | "requested"
  | "granted"
  | "denied"
  | "expired"
  | "awaiting_verification";

export interface ConsentRecord {
  id: string;
  overallStatus: string;
  state: ConsentState;
  source: string;
  recordedAt?: string;
  scopeSummary: string;
  expiresOrWithdrawnAt?: string;
}

export interface DepartmentFieldPermission {
  fieldName: string;
  category: "required" | "permitted" | "restricted";
  authorized: boolean;
  reason?: string;
}

export interface DepartmentSharingScope {
  departmentId: string;
  departmentName: string;
  purpose: string;
  consentState: ConsentState;
  fields: DepartmentFieldPermission[];
  missingAuthorizations: string[];
  approvedInformationSummary: string[];
  redactedInformationSummary: string[];
  authorizedAttachments: string[];
  coordinatorReferralNote?: string;
  canDraftNote: boolean;
}

export type DocumentVerificationState =
  | "not_provided"
  | "uploaded"
  | "verification_required"
  | "approved"
  | "rejected";

export interface CaseDocumentItem {
  id: string;
  title: string;
  fileName?: string;
  fileType?: string;
  requiredForDepartments: string[];
  verificationState: DocumentVerificationState;
  uploadedAt?: string;
  scopedPreviewAvailable: boolean;
}

export interface PermissionsWorkspaceData {
  caseId: string;
  consentRecord: ConsentRecord | null;
  agentStatus: string;
  agentSteps: AgentActivityStep[];
  departments: DepartmentSharingScope[];
  documents: CaseDocumentItem[];
  planApproved: boolean;
  canApprovePlan: boolean;
  canProceedToRouting: boolean;
  blockingReasons: string[];
}

export type RoutingRole = "primary" | "supporting" | "conditional" | "alternative";

export interface DepartmentRoutingNode {
  id: string;
  departmentName: string;
  role: RoutingRole;
  priorityRank: number;
  selectionRationale: string;
  requirementAddressed: string;
  proposedTask: string;
  permittedInformation: string[];
  policyEvidence: Array<{
    sourceDocument: string;
    section?: string;
    excerpt: string;
    sourceUri?: string;
  }>;
  availability: string;
  assignedOwner?: string;
  dependencies: string[];
  alternativeRouting?: string;
  sharingReadiness: "ready" | "blocked" | "partial";
  includedInPlan: boolean;
}

export interface SupportPlanTask {
  id: string;
  departmentId: string;
  departmentName: string;
  role: RoutingRole;
  sequenceOrder: number;
  taskDescription: string;
  dependsOnTaskIds: string[];
  conditionNote?: string;
}

export interface RoutingWorkspaceData {
  caseId: string;
  summary: {
    verifiedRequirementsCount: number | null;
    recommendationsCount: number | null;
    knowledgeSourcesCount: number | null;
    validationStatus: string;
    directoryFreshness: string;
  };
  nodes: DepartmentRoutingNode[];
  consultedSources: Array<{
    documentTitle: string;
    department: string;
    effectiveDate?: string;
    excerpt: string;
  }>;
  planTasks: SupportPlanTask[];
  planApproved: boolean;
  canApprovePlan: boolean;
  canProceedToFollowThrough: boolean;
  blockingReasons: string[];
}

export type HandoffStatus =
  | "draft"
  | "approved"
  | "sent"
  | "awaiting_acceptance"
  | "accepted"
  | "in_progress"
  | "completed"
  | "declined"
  | "overdue"
  | "escalated";

export interface DepartmentalHandoff {
  id: string;
  departmentId: string;
  departmentName: string;
  assignedOwner?: string;
  status: HandoffStatus;
  permissionValidated: boolean;
  deliveryConfirmed: boolean;
  deliveryProviderStatus?: string;
  acceptanceStatusLabel: string;
  acknowledgmentDeadline?: string;
  nextAction?: string;
  taskSummary: string;
  declinedReason?: string;
  alternativeProposal?: {
    id: string;
    targetDepartmentName: string;
    rationale: string;
    status: "pending_review" | "approved" | "rejected";
  };
}

export interface CaseTimelineEvent {
  id: string;
  timestamp: string;
  actor: string;
  action: string;
  result: string;
  checkpointKey?: string;
  status: "completed" | "pending" | "warning" | "error";
}

export interface EmailDispatchRecord {
  id: string;
  category: "referral" | "progress" | "resolution_report";
  recipientLabel: string;
  recipientAddress?: string;
  subject: string;
  bodyPreview: string;
  authorizedAttachments: string[];
  providerDeliveryStatus?: string;
  dispatchedAt?: string;
  canSend: boolean;
  blockedReason?: string;
}

export interface ResolutionReportDraft {
  originalConcernSummary: string;
  departmentsAndActionsSummary: string;
  resolutionOutcome: string;
  nextSteps: string;
  authorizedContact: string;
  completionDate?: string;
  isFinalApproved: boolean;
}

export interface FollowThroughWorkspaceData {
  caseId: string;
  metrics: {
    referralsPrepared: number | null;
    referralsSent: number | null;
    acceptedHandoffs: number | null;
    awaitingAck: number | null;
    overdueActions: number | null;
    completedTasks: number | null;
  };
  handoffs: DepartmentalHandoff[];
  timeline: CaseTimelineEvent[];
  continuitySummary: {
    pendingAcknowledgmentsCount: number;
    upcomingFollowUpsCount: number;
    overdueActionsCount: number;
    declinedReferralsCount: number;
    alternativeProposalsCount: number;
    coordinatorApprovalsRequiredCount: number;
  };
  emails: EmailDispatchRecord[];
  resolutionReport: ResolutionReportDraft | null;
  auditActors: {
    coordinator: string;
    handoffAgent: string;
    continuityAgent: string;
    departmentalRecipient: string;
  };
  caseOutcomeState: "open" | "escalated_open" | "resolved_pending_approval" | "closed";
  canApproveClosure: boolean;
  closureBlockingReasons: string[];
}
