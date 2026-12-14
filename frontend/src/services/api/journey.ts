import { apiRequest } from "@/services/api/client";

export type TimelineStatus =
  | "planned"
  | "awaiting_update"
  | "in_progress"
  | "completed";

export interface SharedItem {
  label: string;
  text: string;
  whyRelevant: string;
}

export type SharingDecision = "approved" | "rejected";

export interface SharingDepartment {
  departmentId: string;
  name: string;
  icon: string;
  whyRelevant: string;
  problemAddressed: string;
  assistance: string;
  explanation: string;
  selected: boolean;
  expectedHelp: string | null;
  items: SharedItem[];
  proposalHash: string | null;
  decision: "pending" | SharingDecision;
  decidedAt: string | null;
}

export interface SharingPlan {
  planId: string;
  version: number;
  status: "recommended" | "proposed" | "approved";
  approvedAt: string | null;
  departments: SharingDepartment[];
}

export interface RoadmapAction {
  actionId: string;
  key: string;
  departmentId: string;
  departmentName: string;
  icon: string;
  title: string;
  description: string;
  whyNeeded: string;
  howItHelps: string;
  expectedOutcome: string;
  deliverable: string;
  estimatedDays: number;
  dependsOn: string[];
  status: TimelineStatus;
  plannedStart: string | null;
  plannedEnd: string | null;
  actualStartedAt: string | null;
  actualCompletedAt: string | null;
  verifiedResult: string | null;
}

export interface Roadmap {
  roadmapId: string;
  version: number;
  sharingPlanVersion: number;
  status: "draft" | "approved";
  planHash: string;
  problemStatement: string;
  expectedOutcome: string;
  totalWorkingDays: number;
  approvedAt: string | null;
  actions: RoadmapAction[];
  completedCount: number;
  inProgressCount: number;
  outcomePlannedFor: string | null;
}

export interface Outcome {
  outcomeId: string;
  phase: "planned" | "in_progress" | "completed";
  problem: string;
  supportPathway: string;
  departments: Array<{ name: string; work: string[] }>;
  verifiedResults: Array<{
    department: string;
    action: string;
    result: string;
    completedAt: string;
  }>;
  nextSteps: string[];
  goodToKnow: string[];
  createdAt: string;
}

export interface Journey {
  caseId: string;
  caseReady: boolean;
  problemSummary: string;
  timezone: string;
  hasEarlierRecords: boolean;
  maskedEmail: string | null;
  sharing: SharingPlan | null;
  roadmap: Roadmap | null;
  outcome: Outcome | null;
  email: {
    status: "sending" | "sent" | "failed";
    sentAt: string | null;
    lastAttemptAt: string;
  } | null;
}

export interface StudentContact {
  maskedEmail: string | null;
  linkedToStudent: boolean;
}

/** The engine may wait out a provider rate limit, so give it time before giving up. */
const ENGINE_TIMEOUT_MS = 150_000;
const STUDENT_CODE_KEY = "loopback.studentAccessCode";

export function saveStudentAccessCode(code: string): void {
  window.sessionStorage.setItem(STUDENT_CODE_KEY, code.trim());
}

function studentHeaders(): Record<string, string> {
  const code = window.sessionStorage.getItem(STUDENT_CODE_KEY);
  // The development role header is ignored by the backend outside local development.
  return code
    ? { Authorization: `Bearer ${code}` }
    : { "X-Dev-Role": "student" };
}

function journeyRequest(
  caseId: string,
  path = "",
  body?: unknown,
  signal?: AbortSignal
): Promise<Journey> {
  return apiRequest<Journey>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/journey${path}`,
    {
      method: path ? "POST" : "GET",
      body,
      headers: studentHeaders(),
      signal,
      timeoutMs: path ? ENGINE_TIMEOUT_MS : undefined,
    }
  );
}

export const fetchJourney = (caseId: string, signal?: AbortSignal) =>
  journeyRequest(caseId, "", undefined, signal);

export const recommendDepartments = (caseId: string) =>
  journeyRequest(caseId, "/recommendations");

export const previewSharing = (caseId: string, departmentIds: string[]) =>
  journeyRequest(caseId, "/sharing-preview", { departmentIds });

export const decideSharing = (
  caseId: string,
  department: SharingDepartment,
  decision: SharingDecision
) =>
  journeyRequest(caseId, "/sharing-decisions", {
    departmentId: department.departmentId,
    decision,
    proposalHash: department.proposalHash,
  });

export const approveSharing = (caseId: string, planId: string) =>
  journeyRequest(caseId, "/sharing-approval", { planId });

export const restartSharing = (caseId: string) =>
  journeyRequest(caseId, "/restart");

export const generateRoadmap = (caseId: string) =>
  journeyRequest(caseId, "/roadmap");

export const approveRoadmap = (caseId: string, roadmap: Roadmap) =>
  journeyRequest(caseId, "/roadmap-approval", {
    roadmapId: roadmap.roadmapId,
    planHash: roadmap.planHash,
  });

export const generateOutcome = (caseId: string) =>
  journeyRequest(caseId, "/outcome");

export const emailOutcome = (caseId: string) =>
  journeyRequest(caseId, "/outcome/email");

function contactRequest(
  caseId: string,
  bearerToken: string,
  body?: { email?: string; studentId?: string }
): Promise<StudentContact> {
  return apiRequest<StudentContact>(
    `/api/v1/cases/${encodeURIComponent(caseId)}/student-contact`,
    {
      method: body ? "PUT" : "GET",
      body,
      headers: bearerToken.trim()
        ? { Authorization: `Bearer ${bearerToken.trim()}` }
        : { "X-Dev-Role": "coordinator" },
    }
  );
}

export const fetchStudentContact = (caseId: string, bearerToken = "") =>
  contactRequest(caseId, bearerToken);

export const saveStudentContact = (
  caseId: string,
  body: { email?: string; studentId?: string },
  bearerToken = ""
) => contactRequest(caseId, bearerToken, body);
