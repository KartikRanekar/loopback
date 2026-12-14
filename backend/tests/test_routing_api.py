from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.models import Case, CaseActivity
from app.db.models_consent import (
    Consent,
    Department,
    DepartmentAccessRule,
    SharingPlan,
    SharingPlanItem,
)
from app.db.models_routing import SupportPlan, SupportPlanTask
from app.db.session import get_db_session
from app.main import app


class _FakeScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalar_one(self) -> Any:
        assert self._items
        return self._items[0]

    def scalars(self) -> _FakeScalarResult:
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class _FakeRoutingSession:
    def __init__(self) -> None:
        self.cases: dict[uuid.UUID, Case] = {}
        self.departments: dict[uuid.UUID, Department] = {}
        self.access_rules: dict[uuid.UUID, DepartmentAccessRule] = {}
        self.consents: dict[uuid.UUID, Consent] = {}
        self.sharing_plans: dict[uuid.UUID, SharingPlan] = {}
        self.support_plans: dict[uuid.UUID, SupportPlan] = {}
        self.activities: list[CaseActivity] = []
        self.pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self.pending.append(obj)

    async def flush(self) -> None:
        await self._persist_pending()

    async def commit(self) -> None:
        await self._persist_pending()

    async def rollback(self) -> None:
        self.pending.clear()

    async def refresh(self, obj: Any) -> None:
        return None

    async def _persist_pending(self) -> None:
        now = datetime.now(UTC)
        for obj in self.pending:
            if isinstance(obj, Case):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.cases[obj.id] = obj
            elif isinstance(obj, Department):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.access_rules = list(obj.access_rules or [])
                self.departments[obj.id] = obj
            elif isinstance(obj, Consent):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.consents[obj.id] = obj
            elif isinstance(obj, SharingPlan):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.items = list(obj.items or [])
                self.sharing_plans[obj.id] = obj
            elif isinstance(obj, SupportPlan):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.tasks = list(obj.tasks or [])
                self.support_plans[obj.id] = obj
            elif isinstance(obj, SupportPlanTask):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.department = self.departments.get(obj.department_id)  # type: ignore[assignment]
                plan = self.support_plans.get(obj.support_plan_id)
                if plan is not None and obj not in plan.tasks:
                    plan.tasks.append(obj)
            elif isinstance(obj, CaseActivity):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.activities.append(obj)
        self.pending.clear()

    async def execute(self, stmt: Any) -> _FakeScalarResult:
        sql = str(stmt)
        params = stmt.compile().params

        if "FROM cases" in sql:
            if not params:
                items = sorted(self.cases.values(), key=lambda c: c.updated_at, reverse=True)
                return _FakeScalarResult(items)
            cid = next(iter(params.values()), None)
            c = self.cases.get(cid)
            return _FakeScalarResult([c] if c else [])

        if "FROM departments" in sql:
            return _FakeScalarResult(
                sorted(self.departments.values(), key=lambda d: d.department_name)
            )

        if "FROM sharing_plans" in sql:
            vals = list(params.values())
            cid = vals[0]
            matches = [p for p in self.sharing_plans.values() if p.case_id == cid]
            if "approved_at IS NOT NULL" in sql:
                matches = [p for p in matches if p.approved_at is not None]
            matches.sort(key=lambda p: p.created_at, reverse=True)
            return _FakeScalarResult(matches)

        if "FROM consents" in sql:
            cid = next(iter(params.values()), None)
            matches = sorted(
                [c for c in self.consents.values() if c.case_id == cid],
                key=lambda c: c.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        if "FROM support_plans" in sql:
            cid = next(iter(params.values()), None)
            matches = [p for p in self.support_plans.values() if p.case_id == cid]
            return _FakeScalarResult(matches)

        return _FakeScalarResult([])


@pytest.fixture
def routing_client():
    fake_session = _FakeRoutingSession()
    test_settings = Settings(
        app_env="testing",
        allow_dev_coordinator_auth=False,
        coordinator_bearer_token="tok-coord",
        administrator_bearer_token="tok-admin",
        chroma_mode="local",
        chroma_persist_dir=".data/nonexistent_test_chroma",
        chroma_collection="nonexistent_test_collection",
    )

    async def _override_session():
        yield fake_session

    app.dependency_overrides[get_db_session] = _override_session
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)
    try:
        yield client, fake_session
    finally:
        app.dependency_overrides.clear()


def _seed_routing_fixtures(
    session: _FakeRoutingSession,
) -> tuple[Case, Department, Department, Consent]:
    now = datetime.now(UTC)
    case = Case(
        id=uuid.uuid4(),
        original_query="I need tuition payment extension before May 20, 2026.",
        extracted_data={
            "is_support_related": True,
            "input_clarity": "clear",
            "problem_summary": "Student requests tuition payment extension.",
            "support_requirements": [
                {
                    "requirement": "Tuition payment extension",
                    "evidence_quote": "need tuition payment extension",
                }
            ],
            "confirmed_facts": [],
            "relevant_deadlines": [],
            "missing_information": [],
        },
        reviewed_data=None,
        status="approved_for_feature_02",
        model_provider="groq",
        model_name="openai/gpt-oss-20b",
        prompt_version="intake-v1.0.0",
        created_at=now,
        updated_at=now,
    )
    session.cases[case.id] = case

    fin_dept = Department(
        id=uuid.uuid4(),
        department_code="financial_aid",
        department_name="Financial Aid",
        description="Tuition payment extensions and scholarship grants.",
        is_active=True,
        created_at=now,
        updated_at=now,
        access_rules=[],
    )
    fin_dept.access_rules = [
        DepartmentAccessRule(
            id=uuid.uuid4(),
            department_id=fin_dept.id,
            role="department_officer",
            information_category="support_requirements",
            permitted_purposes=["tuition_support"],
            is_active=True,
            created_at=now,
        )
    ]
    blocked_dept = Department(
        id=uuid.uuid4(),
        department_code="counseling",
        department_name="Counseling",
        description="Student mental health counseling.",
        is_active=True,
        created_at=now,
        updated_at=now,
        access_rules=[],
    )
    session.departments[fin_dept.id] = fin_dept
    session.departments[blocked_dept.id] = blocked_dept

    consent = Consent(
        id=uuid.uuid4(),
        case_id=case.id,
        consent_status="granted",
        granted_at=now,
        expires_at=None,
        revoked_at=None,
        consent_version=1,
        consent_source="student_authenticated_portal",
        recorded_by="student:tok",
        created_at=now,
        updated_at=now,
    )
    session.consents[consent.id] = consent

    sp = SharingPlan(
        id=uuid.uuid4(),
        case_id=case.id,
        consent_id=consent.id,
        plan_status="partially_authorized",
        policy_version="consent-policy-v1.0.0",
        generated_at=now,
        created_by="coordinator:tok",
        blocked_reasons=[],
        approved_at=now,
        approved_by="coordinator:tok",
        created_at=now,
        updated_at=now,
        items=[],
    )
    sp.items = [
        SharingPlanItem(
            id=uuid.uuid4(),
            sharing_plan_id=sp.id,
            department_id=fin_dept.id,
            department=fin_dept,
            authorization_status="authorized",
            requested_purpose="tuition_support",
            requested_categories=["support_requirements"],
            permitted_categories=["support_requirements"],
            filtered_payload={"support_requirements": ["Tuition payment extension"]},
            excluded_categories=[],
            blocked_reasons=[],
            created_at=now,
        ),
        SharingPlanItem(
            id=uuid.uuid4(),
            sharing_plan_id=sp.id,
            department_id=blocked_dept.id,
            department=blocked_dept,
            authorization_status="blocked",
            requested_purpose="counseling",
            requested_categories=["support_requirements"],
            permitted_categories=[],
            filtered_payload={},
            excluded_categories=[],
            blocked_reasons=["No student consent for counseling."],
            created_at=now,
        ),
    ]
    session.sharing_plans[sp.id] = sp
    return case, fin_dept, blocked_dept, consent


def test_list_cases_returns_persisted_summaries(routing_client) -> None:
    client, session = routing_client
    case, _fin, _blk, _con = _seed_routing_fixtures(session)

    resp = client.get("/api/v1/cases")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["caseId"] == str(case.id)
    assert items[0]["statusLabel"] == "Ready for support"
    assert items[0]["currentStage"] == "permissions"


def test_routing_get_generate_edit_approve_and_revocation_block(routing_client) -> None:
    client, session = routing_client
    case, fin_dept, blocked_dept, consent = _seed_routing_fixtures(session)
    headers = {"Authorization": "Bearer tok-coord"}

    # Missing case -> 404
    missing = client.get(f"/api/v1/cases/{uuid.uuid4()}/routing", headers=headers)
    assert missing.status_code == 404

    # Initial GET returns evaluated nodes + empty knowledge base honestly, no tasks yet
    get_resp = client.get(f"/api/v1/cases/{case.id}/routing", headers=headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["summary"]["verifiedRequirementsCount"] == 1
    assert body["summary"]["validationStatus"] == "Passed"
    assert body["knowledgeBaseStatus"] in {"empty", "unavailable"}
    assert body["planTasks"] == []
    assert body["canApprovePlan"] is False

    # Generate idempotently twice -> same single plan, no duplicate tasks
    gen1 = client.post(f"/api/v1/cases/{case.id}/routing/generate", headers=headers, json={})
    assert gen1.status_code == 200
    assert len(gen1.json()["planTasks"]) == 1
    assert gen1.json()["planTasks"][0]["departmentId"] == str(fin_dept.id)

    gen2 = client.post(f"/api/v1/cases/{case.id}/routing/generate", headers=headers, json={})
    assert gen2.status_code == 200
    assert len(gen2.json()["planTasks"]) == 1

    # Reject saving a task for a blocked department
    bad_draft = client.patch(
        f"/api/v1/cases/{case.id}/routing/plan",
        headers=headers,
        json={
            "planTasks": [
                {
                    "id": "draft-task-1",
                    "departmentId": str(blocked_dept.id),
                    "role": "conditional",
                    "sequenceOrder": 1,
                    "taskDescription": "Should be rejected by backend.",
                    "dependsOnTaskIds": [],
                }
            ]
        },
    )
    assert bad_draft.status_code == 409

    # Save valid draft tasks (edit + add task)
    save_resp = client.patch(
        f"/api/v1/cases/{case.id}/routing/plan",
        headers=headers,
        json={
            "planTasks": [
                {
                    "id": gen2.json()["planTasks"][0]["id"],
                    "departmentId": str(fin_dept.id),
                    "role": "primary",
                    "sequenceOrder": 1,
                    "taskDescription": "Review tuition extension request and verify eligibility.",
                    "dependsOnTaskIds": [],
                },
                {
                    "id": "draft-task-2",
                    "departmentId": str(fin_dept.id),
                    "role": "supporting",
                    "sequenceOrder": 2,
                    "taskDescription": "Confirm May 20, 2026 payment deadline schedule.",
                    "dependsOnTaskIds": [gen2.json()["planTasks"][0]["id"]],
                    "conditionNote": "After initial eligibility check",
                },
            ]
        },
    )
    assert save_resp.status_code == 200
    assert len(save_resp.json()["planTasks"]) == 2
    assert save_resp.json()["planTasks"][0]["taskStatus"] == "draft"
    assert save_resp.json()["canApprovePlan"] is True

    # Approve support plan
    appr_resp = client.post(
        f"/api/v1/cases/{case.id}/routing/approve",
        headers=headers,
        json={"approval_note": "Approved for Stage 4 handoff."},
    )
    assert appr_resp.status_code == 200
    assert appr_resp.json()["planApproved"] is True
    assert appr_resp.json()["planStatus"] == "approved_for_feature_04"
    assert appr_resp.json()["canProceedToFollowThrough"] is True

    # Revoke consent -> live GET immediately blocks Follow-through & re-approval fails
    consent.consent_status = "revoked"
    consent.revoked_at = datetime.now(UTC)
    revoked_get = client.get(f"/api/v1/cases/{case.id}/routing", headers=headers)
    assert revoked_get.status_code == 200
    assert revoked_get.json()["canProceedToFollowThrough"] is False
    assert revoked_get.json()["summary"]["validationStatus"] == "Blocked"

    revoked_appr = client.post(
        f"/api/v1/cases/{case.id}/routing/approve",
        headers=headers,
        json={},
    )
    assert revoked_appr.status_code == 409
