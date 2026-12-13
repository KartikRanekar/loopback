from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.v1.endpoints.intake import get_groq_intake_service
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity, CaseClarificationRequest
from app.db.session import get_db_session
from app.main import app
from app.schemas.intake import IntakeExtractionResult
from app.services.groq_intake import ExtractionOutcome


class _FakeResult:
    def __init__(self, scalar_value: Any) -> None:
        self._scalar_value = scalar_value

    def scalar_one_or_none(self) -> Any:
        return self._scalar_value


class _FakeAsyncSession:
    """In-memory transactional session test double (used strictly in automated tests)."""

    def __init__(self, *, fail_on_commit: bool = False) -> None:
        self.cases: dict[uuid.UUID, Case] = {}
        self.pending: list[Any] = []
        self.fail_on_commit = fail_on_commit
        self.committed = False
        self.rolled_back = False

    def add(self, obj: Any) -> None:
        self.pending.append(obj)

    async def execute(self, stmt: Any) -> _FakeResult:
        # Inspect compiled SQL/params safely for simple UUID or idempotency_key lookups.
        compiled = stmt.compile()
        params = compiled.params
        for key, value in params.items():
            if "idempotency_key" in key:
                found = next(
                    (c for c in self.cases.values() if c.idempotency_key == value),
                    None,
                )
                return _FakeResult(found)
            if "id" in key:
                found = self.cases.get(value)
                return _FakeResult(found)
        return _FakeResult(None)

    async def commit(self) -> None:
        if self.fail_on_commit:
            raise OperationalError("COMMIT", {}, Exception("simulated db outage"))

        now = datetime.now(UTC)
        for obj in self.pending:
            if isinstance(obj, Case):
                if obj.id is None:
                    obj.id = uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.activities = list(obj.activities or [])
                obj.clarification_requests = list(obj.clarification_requests or [])
                self.cases[obj.id] = obj
            elif isinstance(obj, CaseActivity):
                if obj.id is None:
                    obj.id = uuid.uuid4()
                obj.created_at = obj.created_at or now
                parent = self.cases.get(obj.case_id)
                if parent is not None:
                    parent.activities.append(obj)
            elif isinstance(obj, CaseClarificationRequest):
                if obj.id is None:
                    obj.id = uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                parent = self.cases.get(obj.case_id)
                if parent is not None:
                    parent.clarification_requests.append(obj)

        self.pending.clear()
        self.committed = True

    async def rollback(self) -> None:
        self.pending.clear()
        self.rolled_back = True

    async def refresh(self, obj: Any) -> None:
        return None


class _StubGroqIntakeService:
    def __init__(self, outcome: ExtractionOutcome | Exception) -> None:
        self._outcome = outcome
        self.call_count = 0

    async def extract_and_validate(self, query: str) -> ExtractionOutcome:
        self.call_count += 1
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


def _build_outcome(
    *,
    is_support_related: bool = True,
    blocking: bool = False,
) -> ExtractionOutcome:
    extraction = IntakeExtractionResult(
        is_support_related=is_support_related,
        input_clarity="clear" if is_support_related else "unclear",
        problem_summary=(
            "Student requests assistance with tuition deadline extension and advising."
            if is_support_related
            else "Unrelated greeting message."
        ),
        support_requirements=(
            [
                {
                    "requirement": "Tuition payment extension guidance",
                    "evidence_quote": "tuition payment extension",
                }
            ]
            if is_support_related
            else []
        ),
        confirmed_facts=(
            [
                {
                    "fact": "Tuition is due May 15, 2026",
                    "evidence_quote": "due May 15, 2026",
                }
            ]
            if is_support_related
            else []
        ),
        relevant_deadlines=(
            [
                {
                    "original_deadline_wording": "May 15, 2026",
                    "normalized_date": "2026-05-15",
                    "evidence_quote": "due May 15, 2026",
                }
            ]
            if is_support_related
            else []
        ),
        missing_information=(
            [
                {
                    "information_needed": "Student billing term",
                    "why_needed": "Determines which semester invoice applies",
                    "clarification_question": "Which semester is this tuition invoice for?",
                    "blocking_for_approval": blocking,
                }
            ]
            if blocking
            else []
        ),
    )
    return ExtractionOutcome(
        extraction=extraction,
        model_provider="groq",
        model_name="openai/gpt-oss-20b",
        prompt_version="intake-v1.0.0",
        attempts_used=1,
    )


@pytest.fixture
def configured_client():
    fake_session = _FakeAsyncSession()

    def _override_session():
        yield fake_session

    def _make_client(
        *,
        outcome: ExtractionOutcome | Exception | None = None,
        settings_override: Settings | None = None,
        fail_db: bool = False,
    ):
        fake_session.fail_on_commit = fail_db
        stub_service = _StubGroqIntakeService(outcome or _build_outcome())
        app.dependency_overrides[get_db_session] = _override_session
        app.dependency_overrides[get_groq_intake_service] = lambda: stub_service
        if settings_override is not None:
            app.dependency_overrides[get_settings] = lambda: settings_override
        return TestClient(app), fake_session, stub_service

    yield _make_client
    app.dependency_overrides.clear()


def test_intake_validation_empty_whitespace_and_max_length(configured_client) -> None:
    client, _, stub = configured_client(
        settings_override=Settings(intake_max_query_length=50)
    )

    resp_empty = client.post("/api/v1/intake", json={"query": "   "})
    assert resp_empty.status_code == 422
    assert resp_empty.json()["error"]["code"] == "invalid_input"
    assert stub.call_count == 0

    resp_long = client.post("/api/v1/intake", json={"query": "a" * 51})
    assert resp_long.status_code == 422
    assert resp_long.json()["error"]["code"] == "invalid_input"
    assert stub.call_count == 0


def test_intake_rejects_non_support_related_query_without_creating_case(
    configured_client,
) -> None:
    client, session, _ = configured_client(
        outcome=_build_outcome(is_support_related=False)
    )
    resp = client.post("/api/v1/intake", json={"query": "What is the capital of France?"})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "query_not_support_related"
    assert len(session.cases) == 0


def test_intake_database_failure_rolls_back_and_returns_503(configured_client) -> None:
    client, session, _ = configured_client(fail_db=True)
    resp = client.post(
        "/api/v1/intake",
        json={"query": "I need a tuition payment extension due May 15, 2026."},
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "database_unavailable"
    assert session.rolled_back is True
    assert session.committed is False


def test_intake_llm_error_does_not_create_case(configured_client) -> None:
    client, session, _ = configured_client(
        outcome=AppError(
            code="llm_unavailable",
            message="LLM unavailable",
            status_code=503,
        )
    )
    resp = client.post(
        "/api/v1/intake",
        json={"query": "I need a tuition payment extension due May 15, 2026."},
    )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "llm_unavailable"
    assert len(session.cases) == 0


def test_intake_idempotency_create_retrieve_review_clarify_and_approve(
    configured_client,
) -> None:
    test_settings = Settings(
        app_env="production",
        coordinator_bearer_token="secret-coord-token",
        allow_dev_coordinator_auth=False,
    )
    client, session, stub = configured_client(
        outcome=_build_outcome(blocking=True),
        settings_override=test_settings,
    )
    query_text = "  I need a tuition payment extension because it is due May 15, 2026.  "

    # 1. Create case
    create_resp = client.post(
        "/api/v1/intake",
        headers={"Idempotency-Key": "req-001"},
        json={"query": query_text},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    case_id = created["id"]
    assert created["original_query"] == query_text.strip()
    assert created["status"] == "extracted"
    assert created["reviewed_data"] is None
    assert [a["event_type"] for a in created["activities"]] == [
        "case_created",
        "extraction_completed",
    ]
    assert stub.call_count == 1

    # 2. Idempotent replay does NOT invoke Groq again or duplicate case
    replay_resp = client.post(
        "/api/v1/intake",
        headers={"Idempotency-Key": "req-001"},
        json={"query": query_text.strip()},
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["id"] == case_id
    assert stub.call_count == 1
    assert len(session.cases) == 1

    # Idempotency conflict with different query
    conflict_resp = client.post(
        "/api/v1/intake",
        headers={"Idempotency-Key": "req-001"},
        json={"query": "Completely different student support concern."},
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["error"]["code"] == "idempotency_conflict"

    # 3. Retrieve case & nonexistent UUID
    get_resp = client.get(f"/api/v1/cases/{case_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == case_id

    missing_resp = client.get(f"/api/v1/cases/{uuid.uuid4()}")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "case_not_found"

    bad_uuid_resp = client.get("/api/v1/cases/not-a-uuid")
    assert bad_uuid_resp.status_code == 422
    assert bad_uuid_resp.json()["error"]["code"] == "invalid_input"

    # 4. Approval blocked without auth
    no_auth_resp = client.post(f"/api/v1/cases/{case_id}/approve")
    assert no_auth_resp.status_code == 401
    assert no_auth_resp.json()["error"]["code"] == "coordinator_auth_required"

    # 5. Approval blocked when request tries to spoof approved_by
    spoof_resp = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers={"Authorization": "Bearer secret-coord-token"},
        json={"approved_by": "spoofed@admin"},
    )
    assert spoof_resp.status_code == 422
    assert spoof_resp.json()["error"]["code"] == "invalid_input"

    # 6. Approval blocked while blocking missing information is unresolved
    blocked_resp = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers={"Authorization": "Bearer secret-coord-token"},
    )
    assert blocked_resp.status_code == 409
    assert blocked_resp.json()["error"]["code"] == "invalid_case_state"

    # 7. Request clarification (must NOT claim email was sent)
    clarify_resp = client.post(
        f"/api/v1/cases/{case_id}/clarification-requests",
        json={
            "questions": ["Which semester is this tuition invoice for?"],
            "coordinator_note": "Ask student during advising check-in.",
        },
    )
    assert clarify_resp.status_code == 201
    clarify_body = clarify_resp.json()
    assert clarify_body["status"] == "recorded"
    assert clarify_body["email_sent"] is False

    # Empty clarification question rejected
    empty_clarify = client.post(
        f"/api/v1/cases/{case_id}/clarification-requests",
        json={"questions": ["   "]},
    )
    assert empty_clarify.status_code == 422

    # 8. Coordinator review edits saved separately without altering extracted_data or original_query
    immutable_reject = client.patch(
        f"/api/v1/cases/{case_id}/review",
        json={
            "problem_summary": "Edited summary",
            "original_query": "Tampered query",
        },
    )
    assert immutable_reject.status_code == 422

    review_resp = client.patch(
        f"/api/v1/cases/{case_id}/review",
        json={
            "problem_summary": "Student requests tuition extension for Spring 2026.",
            "support_requirements": created["extracted_data"]["support_requirements"],
            "confirmed_facts": created["extracted_data"]["confirmed_facts"],
            "relevant_deadlines": created["extracted_data"]["relevant_deadlines"],
            "missing_information": [
                {
                    "information_needed": "Student billing term",
                    "why_needed": "Determines which semester invoice applies",
                    "clarification_question": "Which semester is this tuition invoice for?",
                    "blocking_for_approval": True,
                    "resolved": True,
                    "resolution_note": "Confirmed Spring 2026.",
                }
            ],
            "coordinator_notes": "Ready for Feature 02 permissions review.",
        },
    )
    assert review_resp.status_code == 200
    reviewed = review_resp.json()
    assert reviewed["status"] == "in_review"
    assert reviewed["original_query"] == query_text.strip()
    assert reviewed["extracted_data"] == created["extracted_data"]
    assert reviewed["reviewed_data"]["coordinator_notes"] == (
        "Ready for Feature 02 permissions review."
    )

    # 9. Coordinator approval now succeeds
    approve_resp = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers={"Authorization": "Bearer secret-coord-token"},
        json={"approval_note": "Verified with student during intake."},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "approved_for_feature_02"
    assert approved["approved_by"] == "coordinator:bearer-token"
    assert approved["approved_at"] is not None
    assert [a["event_type"] for a in approved["activities"]] == [
        "case_created",
        "extraction_completed",
        "clarification_requested",
        "review_saved",
        "case_approved",
    ]
    # Ensure full student narrative is not duplicated into activity metadata
    for act in approved["activities"]:
        assert query_text.strip() not in str(act["event_metadata"])


def test_dev_coordinator_auth_disabled_in_production_and_guarded_in_dev(
    configured_client,
) -> None:
    # Even if allow_dev_coordinator_auth=True, production MUST reject unauthenticated approval
    prod_settings = Settings(
        app_env="production",
        allow_dev_coordinator_auth=True,
        coordinator_bearer_token=None,
    )
    client, _, _ = configured_client(settings_override=prod_settings)
    create_resp = client.post(
        "/api/v1/intake",
        json={"query": "I need a tuition payment extension due May 15, 2026."},
    )
    case_id = create_resp.json()["id"]
    prod_approve = client.post(f"/api/v1/cases/{case_id}/approve")
    assert prod_approve.status_code == 401
    assert prod_approve.json()["error"]["code"] == "coordinator_auth_required"

    # In development + explicit opt-in, approval records dev_unauthenticated
    dev_settings = Settings(
        app_env="development",
        allow_dev_coordinator_auth=True,
    )
    app.dependency_overrides[get_settings] = lambda: dev_settings
    dev_approve = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers={"X-Dev-Coordinator-Id": "local-tester"},
    )
    assert dev_approve.status_code == 200
    assert dev_approve.json()["approved_by"] == "dev-unauthenticated:local-tester"
    assert dev_approve.json()["activities"][-1]["actor_type"] == "dev_unauthenticated"
