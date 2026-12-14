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
