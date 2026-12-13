# LOOPBACK Frontend-to-Backend API Contract

Base URL configuration: `NEXT_PUBLIC_API_BASE_URL` (default local dev: `http://127.0.0.1:8000`).  
All case workflow endpoints live under FastAPI `API_V1_PREFIX=/api/v1`.  
No LLM keys, Supabase service-role keys, ChromaDB credentials, or email provider credentials may ever be exposed in `NEXT_PUBLIC_*` environment variables or browser code.

---

## 1. Currently Implemented FastAPI Endpoints

### `GET /api/v1/health`
- **Status**: Implemented in `backend/app/api/v1/endpoints/health.py`

### Feature 01 — Story-to-Case Intelligence (`backend/app/api/v1/endpoints/intake.py`)
- `POST /api/v1/intake` — Extracts via Groq, validates 3 layers, persists `Case` + `CaseActivity`, returns `CaseResponse` (`id`, `original_query`, `extracted_data`, `reviewed_data`, `status`, timestamps, `activities`, `clarification_requests`).
- `GET /api/v1/cases/{case_id}` — Retrieves `CaseResponse` by UUID.
- `PATCH /api/v1/cases/{case_id}/review` — Saves coordinator review edits into `reviewed_data` (`status` -> `in_review`), leaving `original_query` and `extracted_data` unchanged.
- `POST /api/v1/cases/{case_id}/clarification-requests` — Records clarification questions (`status: "recorded"`, `email_sent: false`), transitions case `status` -> `awaiting_clarification`.
- `POST /api/v1/cases/{case_id}/approve` — Coordinator-authenticated approval (`status` -> `approved_for_feature_02`) after verifying no unresolved blocking `missing_information` items remain.

---

## 2. Still-Missing Backend Endpoints (Contracts Required for Features 02–04)

Until these endpoints are implemented in FastAPI, the frontend displays honest unavailable/empty states and preserves user drafts without fabricating data or simulating success.

### `GET /api/v1/cases`
Lists existing support cases for the shared engine header case selector.
- **Response (`200 OK`)**:
  ```json
  [
    {
      "caseId": "string",
      "title": "string (optional)",
      "statusLabel": "string",
      "currentStage": "intake | permissions | routing | follow-through",
      "updatedAt": "ISO-8601 string (optional)"
    }
  ]
  ```

---

### 2.2 Stage 2: Permissions (`/engine/permissions`)

#### `GET /api/v1/cases/{caseId}/permissions`
Returns `PermissionsWorkspaceData`: student consent record (`consentRecord` nullable), agent activity steps, department sharing matrix (field-level `required | permitted | restricted` + `authorized` boolean + permission-filtered `approvedInformationSummary` and `redactedInformationSummary`), required/uploaded documents, and `canApprovePlan` / `canProceedToRouting` gates.
- **Invariant**: Restricted fields must be redacted server-side before returning previews. Coordinators cannot grant consent directly.

#### `POST /api/v1/cases/{caseId}/permissions/evaluate`
Evaluates departmental scopes against verified consent records (`PermissionsWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/permissions/request-consent`
Dispatches a consent request to the student `{ "departmentIds": ["string"] (optional) }` (`PermissionsWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/permissions/clarifications`
Requests consent scope clarification `{ "message": "string" }` (`PermissionsWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/permissions/document-requests`
Requests a supporting document `{ "documentTitle": "string" }` (`PermissionsWorkspaceData` response).

#### `PATCH /api/v1/cases/{caseId}/permissions/notes`
Saves scoped coordinator referral framing note `{ "departmentId": "string", "coordinatorReferralNote": "string" }` (`PermissionsWorkspaceData` response; backend verifies consent is granted for that department).

#### `POST /api/v1/cases/{caseId}/permissions/documents`
Multipart form upload (`file` field) returning `CaseDocumentItem`.

#### `POST /api/v1/cases/{caseId}/permissions/approve`
Approves the permission plan when all mandatory consents and document verifications are satisfied (`PermissionsWorkspaceData` response).

---

### 2.3 Stage 3: Routing (`/engine/routing`)

#### `GET /api/v1/cases/{caseId}/routing`
Returns `RoutingWorkspaceData`: summary metrics, `nodes` (`DepartmentRoutingNode[]` with sections A–I, retrieved `policyEvidence`, availability, dependencies, and sharing readiness without fabricated match percentages), `consultedSources` (ChromaDB policy excerpts + metadata), `planTasks`, and `canApprovePlan` / `canProceedToFollowThrough` gates.

#### `POST /api/v1/cases/{caseId}/routing/generate`
Runs Routing Agent against verified case requirements, permission scopes, and ChromaDB institutional directory (`RoutingWorkspaceData` response).

#### `PATCH /api/v1/cases/{caseId}/routing/plan`
Saves coordinator edits to `{ "planTasks": SupportPlanTask[] }` (`RoutingWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/routing/approve`
Records coordinator approval of the support plan (`RoutingWorkspaceData` response).

---

### 2.4 Stage 4: Follow-through (`/engine/follow-through`)

#### `GET /api/v1/cases/{caseId}/follow-through`
Returns `FollowThroughWorkspaceData`: 6 progress metrics, `handoffs` (`DepartmentalHandoff[]` distinguishing `draft`, `approved`, `sent`, `awaiting_acceptance`, `accepted`, `in_progress`, `completed`, `declined`, `overdue`, `escalated`), backend-confirmed `timeline` events, `continuitySummary`, `emails` (`EmailDispatchRecord[]` with provider-confirmed delivery status only), `resolutionReport` draft, `auditActors`, `caseOutcomeState`, and `canApproveClosure`.

#### `POST /api/v1/cases/{caseId}/follow-through/handoffs/{handoffId}/send`
Dispatches an approved departmental referral (`FollowThroughWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/follow-through/handoffs/{handoffId}/follow-up`
Dispatches a follow-up reminder on a pending/overdue handoff (`FollowThroughWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/follow-through/handoffs/{handoffId}/alternative-routing`
Approves an alternative routing proposal `{ "proposalId": "string" }` (`FollowThroughWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/follow-through/emails/{emailId}/send`
Sends a departmental referral, student milestone update, or final resolution report via configured backend email provider (`EmailDispatchRecord` response).

#### `PATCH /api/v1/cases/{caseId}/follow-through/resolution-report`
Updates resolution report draft fields (`FollowThroughWorkspaceData` response).

#### `POST /api/v1/cases/{caseId}/follow-through/close`
Records mandatory human coordinator closure approval `{ "outcomeNotes": "string" }` (`FollowThroughWorkspaceData` response; backend rejects closure if unresolved handoffs remain).
