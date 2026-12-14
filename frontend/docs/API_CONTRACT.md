# LOOPBACK Frontend-to-Backend API Contract

Base URL configuration: `NEXT_PUBLIC_API_BASE_URL` (default local dev: `http://127.0.0.1:8000`).  
All case workflow endpoints live under FastAPI `API_V1_PREFIX=/api/v1`.  
No LLM keys, Supabase service-role keys, ChromaDB credentials, or email provider credentials may ever be exposed in `NEXT_PUBLIC_*` environment variables or browser code.

---

## 1. Currently Implemented FastAPI Endpoints

### `GET /api/v1/health`
- **Status**: Implemented in `backend/app/api/v1/endpoints/health.py`

### Feature 01 — Story-to-Case Intelligence (`backend/app/api/v1/endpoints/intake.py`)
- `GET /api/v1/cases` — Lists persisted cases (`CaseSummaryListItem[]`).
- `POST /api/v1/intake` — Extracts via Groq, validates 3 layers, persists `Case` + `CaseActivity`, returns `CaseResponse` (`id`, `original_query`, `extracted_data`, `reviewed_data`, `status`, timestamps, `activities`, `clarification_requests`).
- `GET /api/v1/cases/{case_id}` — Retrieves `CaseResponse` by UUID.
- `PATCH /api/v1/cases/{case_id}/review` — Saves coordinator review edits into `reviewed_data` (`status` -> `in_review`), leaving `original_query` and `extracted_data` unchanged.
- `POST /api/v1/cases/{case_id}/clarification-requests` — Records clarification questions (`status: "recorded"`, `email_sent: false`), transitions case `status` -> `awaiting_clarification`.
- `POST /api/v1/cases/{case_id}/approve` — Coordinator-authenticated approval (`status` -> `approved_for_feature_02`) after verifying no unresolved blocking `missing_information` items remain.

### Features 02, 03 and 04: student journey (`backend/app/api/v1/endpoints/journey.py`)

Client: `src/services/api/journey.ts`. Every call returns the whole `Journey` object, so a screen
always shows state the backend has confirmed. All paths start with `/api/v1/cases/{case_id}`.

| Call | Body | Effect |
| --- | --- | --- |
| `GET /journey` | | Current state |
| `POST /journey/recommendations` | | Recommend departments |
| `POST /journey/sharing-preview` | `{departmentIds}` | Propose the minimum details for each |
| `POST /journey/sharing-decisions` | `{departmentId, decision, proposalHash}` | `approved` or `rejected` |
| `POST /journey/sharing-approval` | `{planId}` | Approve the reviewed plan |
| `POST /journey/restart` | | Withdraw approval and choose again |
| `POST /journey/roadmap` | | Build the roadmap from approved details |
| `POST /journey/roadmap-approval` | `{roadmapId, planHash}` | Approve it and set planned dates |
| `POST /journey/outcome` | | Write the outcome for the current progress |
| `POST /journey/outcome/email` | | Email it; succeeds only when the mail server confirms |

These are student-only, except that staff may read `GET /journey`. Repeating a call is safe: it
returns the existing result instead of creating a second one.

Staff (coordinator or administrator): `GET` and `PUT /student-contact` with `{email?, studentId?}`.

Department officers: `GET /journey/department-view` and
`POST /journey/actions/{action_id}/updates` with `{status, note}`.

Errors are `{"error": {"code", "message", "details"}}`, and `message` is written to be shown to
students. Security model and settings: `backend/docs/student-journey.md`.

### Earlier endpoints

The older consent, routing and follow-through endpoints still exist for historical records and for
department, policy and document administration. The website no longer calls them, and they refuse
changes to a case that has an approved journey plan.
