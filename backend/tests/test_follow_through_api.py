from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.db.models import Case, CaseActivity
from app.db.models_consent import (
    CaseDocument,
    Consent,
    Department,
    SharingPlan,
    SharingPlanItem,
)
from app.db.models_follow_through import (
    AlternativeRoutingProposal,
    CaseOutcome,
    CommunicationRecord,
    DepartmentalHandoff,
)
from app.db.models_routing import SupportPlan, SupportPlanTask
from app.db.session import get_db_session
from app.main import app
from app.services.email_provider import EmailDeliveryResult


class _FakeScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalars(self) -> _FakeScalarResult:
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class _FakeFollowThroughSession:
    def __init__(self) -> None:
        self.cases: dict[uuid.UUID, Case] = {}
        self.departments: dict[uuid.UUID, Department] = {}
        self.consents: dict[uuid.UUID, Consent] = {}
        self.sharing_plans: dict[uuid.UUID, SharingPlan] = {}
        self.documents: dict[uuid.UUID, CaseDocument] = {}
        self.support_plans: dict[uuid.UUID, SupportPlan] = {}
        self.handoffs: dict[uuid.UUID, DepartmentalHandoff] = {}
        self.proposals: dict[uuid.UUID, AlternativeRoutingProposal] = {}
        self.emails: dict[uuid.UUID, CommunicationRecord] = {}
        self.outcomes: dict[uuid.UUID, CaseOutcome] = {}
        self.activities: list[CaseActivity] = []
        self.pending: list[Any] = []

    def add(self, obj: Any) -> None:
        self.pending.append(obj)

    async def flush(self) -> None:
        await self._persist()

    async def commit(self) -> None:
        await self._persist()

    async def rollback(self) -> None:
        self.pending.clear()

    async def _persist(self) -> None:
        now = datetime.now(UTC)
        for obj in self.pending:
            if isinstance(obj, DepartmentalHandoff):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.department = self.departments.get(obj.department_id)  # type: ignore[assignment]
                obj.proposals = list(obj.proposals or [])
                self.handoffs[obj.id] = obj
            elif isinstance(obj, AlternativeRoutingProposal):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.target_department = self.departments.get(obj.target_department_id)  # type: ignore[assignment]
                self.proposals[obj.id] = obj
                h = self.handoffs.get(obj.handoff_id)
                if h is not None and obj not in h.proposals:
                    h.proposals.insert(0, obj)
            elif isinstance(obj, CommunicationRecord):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.emails[obj.id] = obj
            elif isinstance(obj, CaseOutcome):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.outcomes[obj.case_id] = obj
            elif isinstance(obj, CaseActivity):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.activities.append(obj)
        self.pending.clear()

    async def execute(self, stmt: Any) -> _FakeScalarResult:
        sql = str(stmt)
        params = stmt.compile().params

        if "FROM cases" in sql:
            cid = next(iter(params.values()), None)
            c = self.cases.get(cid)
            return _FakeScalarResult([c] if c else [])

        if "FROM support_plans" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [p for p in self.support_plans.values() if p.case_id == cid]
            )

        if "FROM sharing_plans" in sql:
            cid = next(iter(params.values()), None)
            matches = [
                p
                for p in self.sharing_plans.values()
                if p.case_id == cid and p.approved_at is not None
            ]
            return _FakeScalarResult(matches)

        if "FROM consents" in sql:
            cid = next(iter(params.values()), None)
            matches = sorted(
                [c for c in self.consents.values() if c.case_id == cid],
                key=lambda c: c.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        if "FROM case_documents" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [d for d in self.documents.values() if d.case_id == cid]
            )

        if "FROM departmental_handoffs" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [h for h in self.handoffs.values() if h.case_id == cid]
            )

        if "FROM communication_records" in sql:
            cid = next(iter(params.values()), None)
            matches = sorted(
                [e for e in self.emails.values() if e.case_id == cid],
                key=lambda e: e.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        if "FROM case_outcomes" in sql:
            cid = next(iter(params.values()), None)
            o = self.outcomes.get(cid)
            return _FakeScalarResult([o] if o else [])

        if "FROM case_activities" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [a for a in self.activities if a.case_id == cid]
            )

        if "FROM departments" in sql:
            vals = list(params.values())
            if vals and isinstance(vals[0], (list, tuple, set)):
                id_set = set(vals[0])
                return _FakeScalarResult(
                    [d for d in self.departments.values() if d.id in id_set]
                )
            id_set = set(vals)
            return _FakeScalarResult(
                [d for d in self.departments.values() if d.id in id_set]
            )

        return _FakeScalarResult([])


@pytest.fixture
def follow_through_client():
    fake_session = _FakeFollowThroughSession()
    test_settings = Settings(
        app_env="testing",
        allow_dev_coordinator_auth=False,
        coordinator_bearer_token="tok-coord",
        department_officer_bearer_token="tok-officer",
        administrator_bearer_token="tok-admin",
        email_provider=None,
        email_api_key=None,
        email_from=None,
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


def _seed_approved_f3_case(
    session: _FakeFollowThroughSession,
    *,
    f3_approved: bool = True,
) -> tuple[Case, Department, Department, Consent]:
    now = datetime.now(UTC)
    case = Case(
        id=uuid.uuid4(),
        original_query="I need tuition extension support.",
        extracted_data={
            "is_support_related": True,
            "input_clarity": "clear",
            "problem_summary": "Student needs tuition extension support.",
            "support_requirements": [
                {"requirement": "Tuition extension", "evidence_quote": "tuition extension"}
            ],
            "confirmed_facts": [],
            "relevant_deadlines": [],
            "missing_information": [],
        },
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
        description="Tuition grants",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    alt_dept = Department(
        id=uuid.uuid4(),
        department_code="student_accounts",
        department_name="Student Accounts",
        description="Fee deferral billing",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    session.departments[fin_dept.id] = fin_dept
    session.departments[alt_dept.id] = alt_dept

    consent = Consent(
        id=uuid.uuid4(),
        case_id=case.id,
        consent_status="granted",
        granted_at=now,
        consent_version=1,
        consent_source="student_authenticated_portal",
        recorded_by="student:tok",
        created_at=now,
        updated_at=now,
    )
    session.consents[consent.id] = consent

    sh_plan = SharingPlan(
        id=uuid.uuid4(),
        case_id=case.id,
        consent_id=consent.id,
        plan_status="fully_authorized",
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
    sh_plan.items = [
        SharingPlanItem(
            id=uuid.uuid4(),
            sharing_plan_id=sh_plan.id,
            department_id=fin_dept.id,
            department=fin_dept,
            authorization_status="authorized",
            requested_purpose="tuition_support",
            requested_categories=["support_requirements"],
            permitted_categories=["support_requirements"],
            filtered_payload={"support_requirements": ["Tuition extension"]},
            excluded_categories=[],
            blocked_reasons=[],
            created_at=now,
        ),
        SharingPlanItem(
            id=uuid.uuid4(),
            sharing_plan_id=sh_plan.id,
            department_id=alt_dept.id,
            department=alt_dept,
            authorization_status="authorized",
            requested_purpose="tuition_support",
            requested_categories=["support_requirements"],
            permitted_categories=["support_requirements"],
            filtered_payload={"support_requirements": ["Tuition extension"]},
            excluded_categories=[],
            blocked_reasons=[],
            created_at=now,
        ),
    ]
    session.sharing_plans[sh_plan.id] = sh_plan

    sp = SupportPlan(
        id=uuid.uuid4(),
        case_id=case.id,
        sharing_plan_id=sh_plan.id,
        plan_status="approved_for_feature_04" if f3_approved else "draft",
        plan_version=1,
        validation_status="passed",
        blocking_reasons=[],
        recommendations_snapshot=[],
        consulted_sources=[],
        directory_freshness="Updated now",
        created_by="coordinator:tok",
        approved_at=now if f3_approved else None,
        approved_by="coordinator:tok" if f3_approved else None,
        created_at=now,
        updated_at=now,
        tasks=[],
    )
    sp.tasks = [
        SupportPlanTask(
            id=uuid.uuid4(),
            support_plan_id=sp.id,
            department_id=fin_dept.id,
            department=fin_dept,
            role="primary",
            sequence_order=1,
            task_title="Tuition Extension Review",
            requirement_addressed="Tuition extension",
            task_description="Evaluate tuition payment extension request.",
            selection_rationale="Authorized primary department.",
            priority=1,
            permitted_categories=["support_requirements"],
            depends_on_task_ids=[],
            evidence_references=[],
            task_status="approved" if f3_approved else "draft",
            created_at=now,
            updated_at=now,
        )
    ]
    session.support_plans[sp.id] = sp
    return case, fin_dept, alt_dept, consent


def test_follow_through_missing_case_and_unapproved_f3_rejected(follow_through_client) -> None:
    client, session = follow_through_client
    headers = {"Authorization": "Bearer tok-coord"}

    resp_404 = client.get(
        f"/api/v1/cases/{uuid.uuid4()}/follow-through", headers=headers
    )
    assert resp_404.status_code == 404
    assert client.get("/api/v1/cases/not-a-uuid/follow-through", headers=headers).status_code == 422

    unapproved_case, _fin, _alt, _con = _seed_approved_f3_case(session, f3_approved=False)
    prep = client.post(
        f"/api/v1/cases/{unapproved_case.id}/follow-through/prepare",
        headers=headers,
        json={},
    )
    assert prep.status_code == 409


def test_follow_through_prepare_unconfigured_email_ack_progress_alt_and_closure(
    follow_through_client, monkeypatch
) -> None:
    client, session = follow_through_client
    case, _fin, alt_dept, consent = _seed_approved_f3_case(session, f3_approved=True)
    coord_headers = {"Authorization": "Bearer tok-coord"}
    officer_headers = {
        "Authorization": "Bearer tok-officer",
        "X-Department-Code": "financial_aid",
    }

    # 1. Empty initial state
    init_get = client.get(f"/api/v1/cases/{case.id}/follow-through", headers=coord_headers)
    assert init_get.status_code == 200
    assert init_get.json()["handoffs"] == []
    assert init_get.json()["canApproveClosure"] is False

    # 2. Idempotent prepare (twice -> still 1 handoff, 1 preview email)
    p1 = client.post(
        f"/api/v1/cases/{case.id}/follow-through/prepare",
        headers=coord_headers,
        json={},
    )
    assert p1.status_code == 200
    assert len(p1.json()["handoffs"]) == 1
    p2 = client.post(
        f"/api/v1/cases/{case.id}/follow-through/prepare",
        headers=coord_headers,
        json={},
    )
    assert p2.status_code == 200
    assert len(p2.json()["handoffs"]) == 1
    handoff_id = p2.json()["handoffs"][0]["id"]

    # 3. Sending without configured email provider fails honestly (503) and does NOT mark sent
    send_fail = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/send",
        headers=coord_headers,
        json={"recipient_email": "finaid@university.edu"},
    )
    assert send_fail.status_code == 503
    assert send_fail.json()["error"]["code"] == "email_provider_unavailable"
    after_fail = client.get(f"/api/v1/cases/{case.id}/follow-through", headers=coord_headers)
    assert after_fail.json()["handoffs"][0]["status"] == "approved"
    assert after_fail.json()["handoffs"][0]["deliveryConfirmed"] is False
    assert after_fail.json()["metrics"]["referralsSent"] == 0

    # 3b. Undelivered referral cannot be accepted, and coordinator cannot accept on behalf of dept
    undelivered_acc = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers=officer_headers,
        json={"decision": "accepted", "assigned_owner": "Aid Officer Smith"},
    )
    assert undelivered_acc.status_code == 409

    coord_acc = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers=coord_headers,
        json={"decision": "accepted", "assigned_owner": "Coordinator"},
    )
    assert coord_acc.status_code == 403

    wrong_dept = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers={"Authorization": "Bearer tok-officer", "X-Department-Code": "counseling"},
        json={"decision": "accepted", "assigned_owner": "Wrong Officer"},
    )
    assert wrong_dept.status_code == 403

    missing_dept = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers={"Authorization": "Bearer tok-officer"},
        json={"decision": "accepted", "assigned_owner": "No Dept Officer"},
    )
    assert missing_dept.status_code == 403

    # 4. Simulated provider dispatch in test -> marks sent (not accepted!)
    async def _fake_provider_ok(**_kwargs):
        return EmailDeliveryResult(
            delivered=True,
            provider_name="resend",
            provider_status="Accepted by Resend",
            message_id="msg-123",
        )

    import app.services.follow_through_workflow as ft_wf

    monkeypatch.setattr(ft_wf, "dispatch_email_via_provider", _fake_provider_ok)
    sent_ok = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/send",
        headers=coord_headers,
        json={"recipient_email": "finaid@university.edu"},
    )
    assert sent_ok.status_code == 200
    assert sent_ok.json()["handoffs"][0]["status"] == "sent"
    assert sent_ok.json()["handoffs"][0]["deliveryConfirmed"] is True

    # 5. Follow-up reminder preparation & overdue check
    fu = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/follow-up",
        headers=coord_headers,
    )
    assert fu.status_code == 200
    assert fu.json()["continuitySummary"]["upcomingFollowUpsCount"] == 1

    # 6. Department officer accepts handoff with human owner; missing owner -> 422
    missing_owner = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers=officer_headers,
        json={"decision": "accepted", "assigned_owner": ""},
    )
    assert missing_owner.status_code == 422

    acc = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/acknowledge",
        headers=officer_headers,
        json={"decision": "accepted", "assigned_owner": "Aid Officer Smith"},
    )
    assert acc.status_code == 200
    assert acc.json()["handoffs"][0]["status"] == "accepted"
    assert acc.json()["handoffs"][0]["assignedOwner"] == "Aid Officer Smith"
    assert acc.json()["canApproveClosure"] is False

    early_close = client.post(
        f"/api/v1/cases/{case.id}/follow-through/close",
        headers=coord_headers,
        json={"outcomeNotes": "Premature close attempt"},
    )
    assert early_close.status_code == 409

    # 7. Propose alternative routing -> pending coordinator approval blocks closure until reviewed
    prop = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/alternative-proposals",
        headers=coord_headers,
        json={
            "target_department_id": str(alt_dept.id),
            "rationale": "Secondary billing review option.",
        },
    )
    assert prop.status_code == 200
    prop_id = prop.json()["handoffs"][0]["alternativeProposal"]["id"]
    assert prop.json()["continuitySummary"]["alternativeProposalsCount"] == 1

    # Reject alternative proposal and complete primary task with verified outcome notes
    rev_prop = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/alternative-routing",
        headers=coord_headers,
        json={"proposalId": prop_id, "decision": "rejected"},
    )
    assert rev_prop.status_code == 200

    comp = client.patch(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/progress",
        headers=officer_headers,
        json={
            "status": "completed_pending_verification",
            "outcome_notes": "Tuition payment extension granted until May 20, 2026.",
        },
    )
    assert comp.status_code == 200
    assert comp.json()["handoffs"][0]["status"] == "completed_pending_verification"
    # Not verified yet -> closure blocked
    assert comp.json()["canApproveClosure"] is False

    # Coordinator verifies departmental outcome
    ver = client.post(
        f"/api/v1/cases/{case.id}/follow-through/handoffs/{handoff_id}/verify",
        headers=coord_headers,
        json={
            "decision": "verified",
            "verification_note": "Confirmed extension letter in student record.",
        },
    )
    assert ver.status_code == 200
    assert ver.json()["handoffs"][0]["status"] == "verified"
    # Still blocked until resolution report reviewed and student notification recorded
    assert ver.json()["canApproveClosure"] is False

    rep = client.patch(
        f"/api/v1/cases/{case.id}/follow-through/resolution-report",
        headers=coord_headers,
        json={
            "resolutionOutcome": "Tuition payment extension approved until May 20, 2026.",
            "nextSteps": "Student submits installment before May 20.",
        },
    )
    assert rep.status_code == 200
    assert rep.json()["canApproveClosure"] is False

    notif = client.post(
        f"/api/v1/cases/{case.id}/follow-through/student-notification",
        headers=coord_headers,
        json={"method": "In-person student advising update"},
    )
    assert notif.status_code == 200
    assert notif.json()["canApproveClosure"] is True

    # 8. If consent is revoked before closure, closure is blocked
    consent.consent_status = "revoked"
    consent.revoked_at = datetime.now(UTC)
    revoked_close = client.post(
        f"/api/v1/cases/{case.id}/follow-through/close",
        headers=coord_headers,
        json={"outcomeNotes": "Attempt after revocation"},
    )
    assert revoked_close.status_code == 409

    # Restore consent -> coordinator closes case with verified outcome
    consent.consent_status = "granted"
    consent.revoked_at = None
    closed = client.post(
        f"/api/v1/cases/{case.id}/follow-through/close",
        headers=coord_headers,
        json={"outcomeNotes": "All tasks completed and verified with student."},
    )
    assert closed.status_code == 200
    assert closed.json()["caseOutcomeState"] == "closed"
    assert closed.json()["resolutionReport"]["isFinalApproved"] is True
    assert len(closed.json()["timeline"]) >= 4


def test_overdue_handoff_detected_by_deadline(follow_through_client) -> None:
    client, session = follow_through_client
    case, _fin, _alt, _con = _seed_approved_f3_case(session, f3_approved=True)
    headers = {"Authorization": "Bearer tok-coord"}

    prep = client.post(f"/api/v1/cases/{case.id}/follow-through/prepare", headers=headers, json={})
    handoff_id = uuid.UUID(prep.json()["handoffs"][0]["id"])
    handoff = session.handoffs[handoff_id]
    handoff.status = "sent"
    handoff.acknowledgment_deadline = datetime.now(UTC) - timedelta(hours=2)

    get_resp = client.get(f"/api/v1/cases/{case.id}/follow-through", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["handoffs"][0]["status"] == "overdue"
    assert get_resp.json()["metrics"]["overdueActions"] == 1
    assert get_resp.json()["caseOutcomeState"] == "escalated_open"
