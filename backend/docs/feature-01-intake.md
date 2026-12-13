# Feature 01 — Story-to-Case Intelligence (Intake Agent)

## Architecture & Workflow

Feature 01 implements the **Intake Agent** inside the FastAPI backend (`/api/v1`):

1. **Request validation** (`IntakeRequest`): Trims leading/trailing whitespace, rejects empty/whitespace-only inputs, forbids unknown fields, and enforces `INTAKE_MAX_QUERY_LENGTH` (default `5000`).
2. **Idempotency check**: Optional `Idempotency-Key` header or `idempotency_key` body field prevents duplicate case creation on retries (`200 OK` on identical replay, `409 Conflict` if reused with a different query).
3. **Groq structured extraction** (`GroqIntakeService`): Uses `AsyncGroq` with `response_format={"type": "json_schema", "json_schema": {"strict": True, ...}}` and the configured `LLM_MODEL` (`openai/gpt-oss-20b` by default).
4. **Custom 3-layer validation engine** (`validate_intake_extraction`):
   - **Layer A (Structural)**: Strict Pydantic parsing (`extra="forbid"`).
   - **Layer B (Evidence)**: Normalizes case, whitespace, Unicode NFKC, smart quotes, and dashes; verifies every `evidence_quote` in `support_requirements`, `confirmed_facts`, and `relevant_deadlines` is an exact substring of the original query; rejects invented deadlines and ungrounded `normalized_date` values.
   - **Layer C (Completeness & Consistency)**: Ensures meaningful `problem_summary` when `is_support_related=true`, allows empty lists without forcing hallucinations, and avoids numerical confidence scores.
   - Performs at most **one** corrective retry if validation fails; never persists invalid extractions.
5. **Atomic persistence**: Opens one PostgreSQL transaction inserting `cases` + `case_activities`, commits, and returns HTTP `201 Created` only after commit succeeds.
6. **Coordinator review, clarification & approval**:
   - `PATCH /api/v1/cases/{case_id}/review` writes coordinator edits strictly to `reviewed_data` while preserving `original_query` and `extracted_data` unchanged.
   - `POST /api/v1/cases/{case_id}/clarification-requests` stores coordinator-reviewed questions in `case_clarification_requests` (`status="recorded"`, `email_sent=false`) and transitions case status to `awaiting_clarification`.
   - `POST /api/v1/cases/{case_id}/approve` verifies coordinator identity via `get_current_coordinator`, rejects unresolved blocking `missing_information`, and transitions to `approved_for_feature_02`.

Feature 01 intentionally excludes Consent authorization, ChromaDB RAG retrieval, departmental routing, handoff orchestration, and email dispatch.

---

## Configuration & Environment Variables

Copy `.env.example` to `.env` in the repository root (`.gitignore` excludes `.env`). Never commit credentials.

| Variable | Description | Default / Example |
|---|---|---|
| `APP_ENV` | Runtime environment (`development`, `production`) | `development` |
| `DATABASE_URL` | Supabase PostgreSQL connection string | `postgresql://...` |
| `DB_SSL_MODE` | TLS mode passed to `asyncpg` (`require`, `verify-full`, `disable`) | `require` |
| `DB_STATEMENT_CACHE_SIZE` | Optional `asyncpg` prepared statement cache size (`0` auto-applied on port `6543`) | empty / `0` |
| `LLM_PROVIDER` | Must be `groq` for Feature 01 | `groq` |
| `LLM_API_KEY` | Groq API key (server-side only) | *(secret)* |
| `LLM_MODEL` | Groq supported model identifier | `openai/gpt-oss-20b` |
| `LLM_BASE_URL` | Optional custom Groq API base URL (without `/openai/v1`; redundant `/openai/v1` is auto-stripped) | `https://api.groq.com` |
| `LLM_TIMEOUT_SECONDS` | Per-request timeout for Groq API calls | `30` |
| `LLM_MAX_RETRIES` | Transient network/rate-limit retry count | `2` |
| `INTAKE_MAX_QUERY_LENGTH` | Maximum allowed trimmed query length | `5000` |
| `INTAKE_PROMPT_VERSION` | Version tag recorded with every extraction | `intake-v1.0.0` |
| `COORDINATOR_BEARER_TOKEN` | Bearer token for coordinator approval endpoint | *(secret)* |
| `ALLOW_DEV_COORDINATOR_AUTH` | Explicit dev-only opt-in when `APP_ENV=development` | `false` |

### Supabase Connection Mode & TLS Notes

- **Recommended for persistent FastAPI**: Supabase **Session Pooler** (IPv4-compatible, port `5432`) or **Direct** connection (IPv6).
- **Transaction Pooler (port `6543`)**: `build_asyncpg_engine_config` automatically sets `statement_cache_size=0` for `asyncpg` when port `6543` is detected, avoiding PgBouncer prepared-statement conflicts.
- **TLS**: `sslmode` query parameters in `DATABASE_URL` are normalized into `asyncpg` `connect_args["ssl"]`.

---

## Database Schema & Alembic Migrations

Tables created in `backend/alembic/versions/0001_feature_01_intake_tables.py`:

- `cases`: `id` (UUID PK, `gen_random_uuid()`), `original_query` (TEXT NOT NULL), `extracted_data` (JSONB NOT NULL), `reviewed_data` (JSONB NULL), `status` (`CHECK` constrained), `model_provider`, `model_name`, `prompt_version`, `idempotency_key` (UNIQUE NULL), `created_at`, `updated_at`, `approved_at`, `approved_by`.
- `case_activities`: `id` (UUID PK), `case_id` (FK -> `cases.id` `ON DELETE CASCADE`), `event_type`, `actor_type`, `actor_id`, `event_metadata` (JSONB, never stores raw student narrative), `created_at`.
- `case_clarification_requests`: `id` (UUID PK), `case_id` (FK -> `cases.id` `ON DELETE CASCADE`), `questions` (JSONB), `coordinator_note` (TEXT NULL), `status` (`recorded`, `answered`, `cancelled`), `created_at`, `updated_at`.

Apply migrations from `backend/`:

```powershell
alembic upgrade head
```

---

## API Routes & Example Payloads

### `POST /api/v1/intake`
- **Headers**: optional `Idempotency-Key: <key>`
- **Request**:
  ```json
  { "query": "Student requests help extending a tuition bill due on May 15, 2026." }
  ```
- **Responses**: `201 Created` (or `200 OK` on idempotent replay) returning `CaseResponse`; `422` for `invalid_input`, `query_not_support_related`, `evidence_validation_failed`, `llm_extraction_failed`; `409` for `idempotency_conflict`; `503` for `llm_unavailable` or `database_unavailable`.

### `GET /api/v1/cases/{case_id}`
- Accepts UUID `case_id`. Returns `200 OK` with `CaseResponse` (`original_query`, `extracted_data`, `reviewed_data`, `status`, timestamps, `activities`, `clarification_requests`), or `404` `case_not_found`.

### `PATCH /api/v1/cases/{case_id}/review`
- Saves coordinator edits to `reviewed_data` (`status` -> `in_review`). Never modifies `original_query` or `extracted_data`. Rejects immutable fields (`extra="forbid"`) and already-approved cases (`409 invalid_case_state`).

### `POST /api/v1/cases/{case_id}/clarification-requests`
- Body: `{"questions": ["..."], "coordinator_note": "..."}`.
- Returns `201 Created` with `ClarificationRequestResponse` (`status: "recorded"`, `email_sent: false`) and sets case `status` to `awaiting_clarification`.

### `POST /api/v1/cases/{case_id}/approve`
- Optional body: `{"approval_note": "..."}` (`approved_by` in request body is forbidden).
- Requires trusted coordinator auth (`Authorization: Bearer <COORDINATOR_BEARER_TOKEN>`, or guarded local dev mode).
- Rejects unresolved blocking `missing_information` (`409 invalid_case_state`).
- Transitions case to `approved_for_feature_02` and records `approved_at`, `approved_by`, and `case_approved` activity.

---

## Authentication Limitations

Feature 01 defines the `get_current_coordinator` dependency boundary (`app/core/auth.py`):
- Production requires a valid `Authorization: Bearer <token>` matching `COORDINATOR_BEARER_TOKEN` (intended to be replaced by institutional SSO/JWT verification in a dedicated auth module).
- Development-only bypass is strictly guarded behind **both** `APP_ENV=development` **and** `ALLOW_DEV_COORDINATOR_AUTH=true`. It is disabled in all non-development environments and records approvals with `actor_type="dev_unauthenticated"`.

---

## Local Commands

From repository root (`loopback/`):

```powershell
# Install dependencies
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt

# Apply database migrations (from backend/)
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head

# Run API server
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Lint and test
..\.venv\Scripts\python.exe -m ruff check app tests
$env:PYTHONPATH = "backend"
..\.venv\Scripts\python.exe -m pytest backend/tests -q
```
