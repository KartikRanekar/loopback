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
    ConsentAuditHistory,
    ConsentScope,
    Department,
    DepartmentAccessRule,
    InstitutionalPolicy,
    SharingPlan,
    SharingPlanItem,
)
from app.db.session import get_db_session
from app.main import app


class _FakeScalarResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalar_one_or_none(self) -> Any:
        return self._items[0] if self._items else None

    def scalar_one(self) -> Any:
        assert self._items, "Expected scalar_one to find a row"
        return self._items[0]

    def scalars(self) -> _FakeScalarResult:
        return self

    def all(self) -> list[Any]:
        return list(self._items)


class _FakeConsentSession:
    """In-memory async DB session double supporting Feature 01 + Feature 02 models."""

    def __init__(self) -> None:
        self.cases: dict[uuid.UUID, Case] = {}
        self.departments: dict[uuid.UUID, Department] = {}
        self.access_rules: dict[uuid.UUID, DepartmentAccessRule] = {}
        self.policies: dict[uuid.UUID, InstitutionalPolicy] = {}
        self.consents: dict[uuid.UUID, Consent] = {}
        self.consent_scopes: dict[uuid.UUID, ConsentScope] = {}
        self.audit_history: list[ConsentAuditHistory] = []
        self.sharing_plans: dict[uuid.UUID, SharingPlan] = {}
        self.sharing_plan_items: dict[uuid.UUID, SharingPlanItem] = {}
        self.documents: dict[uuid.UUID, CaseDocument] = {}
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
                obj.activities = list(obj.activities or [])
                self.cases[obj.id] = obj
            elif isinstance(obj, Department):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.access_rules = list(obj.access_rules or [])
                self.departments[obj.id] = obj
            elif isinstance(obj, DepartmentAccessRule):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.access_rules[obj.id] = obj
                dept = self.departments.get(obj.department_id)
                if dept is not None and obj not in dept.access_rules:
                    dept.access_rules.append(obj)
            elif isinstance(obj, InstitutionalPolicy):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.policies[obj.id] = obj
            elif isinstance(obj, Consent):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.scopes = list(obj.scopes or [])
                self.consents[obj.id] = obj
            elif isinstance(obj, ConsentScope):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.consent_scopes[obj.id] = obj
                consent = self.consents.get(obj.consent_id)
                if consent is not None and obj not in consent.scopes:
                    consent.scopes.append(obj)
            elif isinstance(obj, ConsentAuditHistory):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.audit_history.append(obj)
            elif isinstance(obj, SharingPlan):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                obj.generated_at = obj.generated_at or now
                obj.items = list(obj.items or [])
                self.sharing_plans[obj.id] = obj
            elif isinstance(obj, SharingPlanItem):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.department = self.departments.get(obj.department_id)  # type: ignore[assignment]
                self.sharing_plan_items[obj.id] = obj
                plan = self.sharing_plans.get(obj.sharing_plan_id)
                if plan is not None and obj not in plan.items:
                    plan.items.append(obj)
            elif isinstance(obj, CaseDocument):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                obj.updated_at = obj.updated_at or now
                self.documents[obj.id] = obj
            elif isinstance(obj, CaseActivity):
                obj.id = obj.id or uuid.uuid4()
                obj.created_at = obj.created_at or now
                self.activities.append(obj)
                parent = self.cases.get(obj.case_id)
                if parent is not None:
                    parent.activities.append(obj)
        self.pending.clear()

    async def execute(self, stmt: Any) -> _FakeScalarResult:
        sql = str(stmt)
        if "journey_sharing_plans" in sql:  # No student journey exists in these cases.
            return _FakeScalarResult([])
        params = stmt.compile().params

        if "FROM cases" in sql:
            cid = next(iter(params.values()), None)
            found = self.cases.get(cid)
            return _FakeScalarResult([found] if found else [])

        if "FROM department_access_rules" in sql:
            vals = list(params.values())
            matches = [
                r
                for r in self.access_rules.values()
                if r.department_id == vals[0]
                and r.role == vals[1]
                and r.information_category == vals[2]
            ]
            return _FakeScalarResult(matches)

        if "FROM departments" in sql:
            if not params:
                items = sorted(self.departments.values(), key=lambda d: d.department_name)
                return _FakeScalarResult(items)
            vals = list(params.values())
            if isinstance(vals[0], (list, tuple, set)):
                id_set = set(vals[0])
                items = [d for d in self.departments.values() if d.id in id_set]
                return _FakeScalarResult(items)
            # Single ID or list from IN clause expansion
            id_set = set(vals)
            items = [d for d in self.departments.values() if d.id in id_set]
            return _FakeScalarResult(items)

        if "FROM institutional_policies" in sql:
            return _FakeScalarResult([p for p in self.policies.values() if p.is_active])

        if "FROM consent_scopes" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [sc for sc in self.consent_scopes.values() if sc.consent_id == cid]
            )

        if "FROM consents" in sql:
            vals = list(params.values())
            if "consents.id =" in sql and "consents.case_id =" in sql:
                found = [
                    c
                    for c in self.consents.values()
                    if c.id == vals[0] and c.case_id == vals[1]
                ]
                return _FakeScalarResult(found)
            if "consents.id =" in sql:
                c = self.consents.get(vals[0])
                return _FakeScalarResult([c] if c else [])
            cid = vals[0]
            matches = sorted(
                [c for c in self.consents.values() if c.case_id == cid],
                key=lambda c: c.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        if "FROM consent_audit_history" in sql:
            cid = next(iter(params.values()), None)
            return _FakeScalarResult(
                [a for a in self.audit_history if a.case_id == cid]
            )

        if "FROM sharing_plan_items" in sql:
            vals = list(params.values())
            matches = [
                it
                for it in self.sharing_plan_items.values()
                if it.sharing_plan_id == vals[0] and it.department_id == vals[1]
            ]
            return _FakeScalarResult(matches)

        if "FROM sharing_plans" in sql:
            vals = list(params.values())
            if "sharing_plans.id =" in sql:
                p = self.sharing_plans.get(vals[0])
                return _FakeScalarResult([p] if p else [])
            cid = vals[0]
            matches = sorted(
                [p for p in self.sharing_plans.values() if p.case_id == cid],
                key=lambda p: p.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        if "FROM case_documents" in sql:
            vals = list(params.values())
            if "case_documents.id =" in sql and "case_documents.case_id =" in sql:
                matches = [
                    d
                    for d in self.documents.values()
                    if d.id == vals[0] and d.case_id == vals[1]
                ]
                return _FakeScalarResult(matches)
            cid = vals[0]
            matches = sorted(
                [d for d in self.documents.values() if d.case_id == cid],
                key=lambda d: d.created_at,
                reverse=True,
            )
            return _FakeScalarResult(matches)

        return _FakeScalarResult([])


def _seed_case(
    session: _FakeConsentSession,
    *,
    status: str = "approved_for_feature_02",
) -> Case:
    now = datetime.now(UTC)
    case_id = uuid.uuid4()
    case = Case(
        id=case_id,
        original_query=(
            "I need a tuition payment extension due May 15, 2026 "
            "and missed two weeks of attendance."
        ),
        extracted_data={
            "is_support_related": True,
            "input_clarity": "clear",
            "problem_summary": "Student requests tuition payment extension and leave support.",
            "support_requirements": [
                {
                    "requirement": "Tuition payment extension",
                    "evidence_quote": "need a tuition payment extension",
                }
            ],
            "confirmed_facts": [
                {
                    "fact": "Tuition payment is due May 15, 2026",
                    "evidence_quote": "due May 15, 2026",
                },
                {
                    "fact": "Missed two weeks of attendance",
                    "evidence_quote": "missed two weeks of attendance",
                },
            ],
            "relevant_deadlines": [
                {
                    "original_deadline_wording": "May 15, 2026",
                    "normalized_date": "2026-05-15",
                    "evidence_quote": "due May 15, 2026",
                }
            ],
            "missing_information": [],
        },
        reviewed_data=None,
        status=status,
        model_provider="groq",
        model_name="openai/gpt-oss-20b",
        prompt_version="intake-v1.0.0",
        created_at=now,
        updated_at=now,
        approved_at=now if status == "approved_for_feature_02" else None,
        approved_by="coordinator:bearer-token"
        if status == "approved_for_feature_02"
        else None,
    )
    session.cases[case_id] = case
    return case


@pytest.fixture
def feature02_client():
    session = _FakeConsentSession()
    settings = Settings(
        app_env="production",
        student_bearer_token="tok-student",
        coordinator_bearer_token="tok-coord",
        department_officer_bearer_token="tok-dept",
        administrator_bearer_token="tok-admin",
        allow_dev_coordinator_auth=False,
    )

    def _override_db():
        yield session

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app), session
    app.dependency_overrides.clear()


def test_unapproved_case_cannot_create_sharing_plan_or_record_consent(
    feature02_client,
) -> None:
    client, session = feature02_client
    unapproved = _seed_case(session, status="extracted")

    resp_consent = client.post(
        f"/api/v1/cases/{unapproved.id}/consents",
        headers={"Authorization": "Bearer tok-student"},
        json={"consent_status": "granted", "scopes": []},
    )
    assert resp_consent.status_code == 409
    assert resp_consent.json()["error"]["code"] == "invalid_case_state"

    resp_plan = client.post(
        f"/api/v1/cases/{unapproved.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": str(uuid.uuid4()),
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information"],
                }
            ]
        },
    )
    assert resp_plan.status_code == 409
    assert resp_plan.json()["error"]["code"] == "invalid_case_state"


def test_rbac_blocks_coordinator_from_granting_student_consent(
    feature02_client,
) -> None:
    client, session = feature02_client
    case = _seed_case(session)

    resp = client.post(
        f"/api/v1/cases/{case.id}/consents",
        headers={"Authorization": "Bearer tok-coord"},
        json={"consent_status": "granted", "scopes": []},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "insufficient_permissions"


def test_full_consent_sharing_plan_isolation_update_and_revocation_flow(
    feature02_client,
) -> None:
    client, session = feature02_client
    case = _seed_case(session)

    # 1. Admin configures two departments + RBAC access rules
    fin_dept = client.post(
        "/api/v1/departments",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "department_code": "financial_aid",
            "department_name": "Financial Aid",
            "description": "Tuition grants and scholarship support.",
        },
    )
    assert fin_dept.status_code == 201
    fin_id = fin_dept.json()["id"]

    acct_dept = client.post(
        "/api/v1/departments",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "department_code": "student_accounts",
            "department_name": "Student Accounts",
            "description": "Billing holds and payment plans.",
        },
    )
    assert acct_dept.status_code == 201
    acct_id = acct_dept.json()["id"]

    for cat in ("financial_information", "support_requirements", "attendance"):
        rule_resp = client.post(
            f"/api/v1/departments/{fin_id}/access-rules",
            headers={"Authorization": "Bearer tok-admin"},
            json={
                "role": "department_officer",
                "information_category": cat,
                "permitted_purposes": ["scholarship_assistance"],
            },
        )
        assert rule_resp.status_code == 201

    acct_rule = client.post(
        f"/api/v1/departments/{acct_id}/access-rules",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "role": "department_officer",
            "information_category": "financial_information",
            "permitted_purposes": ["fee_hold"],
        },
    )
    assert acct_rule.status_code == 201

    # 2. Student grants partial consent ONLY to financial_aid for financial_information
    consent_resp = client.post(
        f"/api/v1/cases/{case.id}/consents",
        headers={"Authorization": "Bearer tok-student"},
        json={
            "consent_status": "partially_granted",
            "expires_at": (datetime.now(UTC) + timedelta(days=14)).isoformat(),
            "scopes": [
                {
                    "department_code": "financial_aid",
                    "information_category": "financial_information",
                    "permitted_purposes": ["scholarship_assistance"],
                    "is_granted": True,
                }
            ],
        },
    )
    assert consent_resp.status_code == 201
    consent_id = consent_resp.json()["id"]

    # 3. Coordinator creates sharing plan across Financial Aid & Student Accounts
    plan_resp = client.post(
        f"/api/v1/cases/{case.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": fin_id,
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information", "attendance"],
                    "coordinator_note": "Prioritize May 15 deadline.",
                },
                {
                    "department_id": acct_id,
                    "requested_purpose": "fee_hold",
                    "requested_categories": ["financial_information"],
                },
            ]
        },
    )
    assert plan_resp.status_code == 201
    plan_data = plan_resp.json()
    assert plan_data["plan_status"] == "partially_authorized"
    plan_id = plan_data["id"]

    items_by_dept = {it["department_id"]: it for it in plan_data["items"]}
    assert items_by_dept[fin_id]["authorization_status"] == "partially_authorized"
    assert items_by_dept[fin_id]["permitted_categories"] == ["financial_information"]
    assert "attendance" not in items_by_dept[fin_id]["filtered_payload"]
    assert items_by_dept[acct_id]["authorization_status"] == "awaiting_consent"
    assert items_by_dept[acct_id]["filtered_payload"] == {}

    # 4. Department isolation: student_accounts officer CANNOT read financial_aid payload
    cross_dept = client.get(
        f"/api/v1/sharing-plans/{plan_id}/departments/{fin_id}",
        headers={
            "Authorization": "Bearer tok-dept",
            "X-Department-Code": "student_accounts",
        },
    )
    assert cross_dept.status_code == 403
    assert cross_dept.json()["error"]["code"] == "department_access_denied"

    own_dept = client.get(
        f"/api/v1/sharing-plans/{plan_id}/departments/{fin_id}",
        headers={
            "Authorization": "Bearer tok-dept",
            "X-Department-Code": "financial_aid",
        },
    )
    assert own_dept.status_code == 200
    assert "financial_information" in own_dept.json()["filtered_payload"]

    # 5. Student updates consent to add attendance -> plan becomes fully authorized for fin_aid
    update_resp = client.patch(
        f"/api/v1/cases/{case.id}/consents/{consent_id}",
        headers={"Authorization": "Bearer tok-student"},
        json={
            "consent_status": "granted",
            "scopes": [
                {
                    "department_code": "financial_aid",
                    "information_category": "attendance",
                    "permitted_purposes": ["scholarship_assistance"],
                    "is_granted": True,
                }
            ],
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["consent_version"] == 2

    plan2_resp = client.post(
        f"/api/v1/cases/{case.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": fin_id,
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information", "attendance"],
                }
            ]
        },
    )
    assert plan2_resp.status_code == 201
    assert plan2_resp.json()["plan_status"] == "fully_authorized"

    # 6. Student revokes consent -> immediate block on future evaluations + immutable audit history
    revoke_resp = client.post(
        f"/api/v1/cases/{case.id}/consents/{consent_id}/revoke",
        headers={"Authorization": "Bearer tok-student"},
        json={"reason": "Student withdrew authorization for external sharing."},
    )
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["consent_status"] == "revoked"

    plan3_resp = client.post(
        f"/api/v1/cases/{case.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": fin_id,
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information"],
                }
            ]
        },
    )
    assert plan3_resp.status_code == 201
    assert plan3_resp.json()["plan_status"] == "blocked"
    assert plan3_resp.json()["items"][0]["filtered_payload"] == {}

    history_resp = client.get(
        f"/api/v1/cases/{case.id}/consent-history",
        headers={"Authorization": "Bearer tok-coord"},
    )
    assert history_resp.status_code == 200
    assert [entry["action"] for entry in history_resp.json()] == [
        "consent_recorded",
        "consent_updated",
        "consent_revoked",
    ]


def test_department_update_deactivate_and_rbac(feature02_client) -> None:
    client, _session = feature02_client
    dept_resp = client.post(
        "/api/v1/departments",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "department_code": "counseling_services",
            "department_name": "Counseling Services",
            "description": "Initial description",
        },
    )
    assert dept_resp.status_code == 201
    dept_id = dept_resp.json()["id"]

    forbidden = client.patch(
        f"/api/v1/departments/{dept_id}",
        headers={"Authorization": "Bearer tok-coord"},
        json={"is_active": False},
    )
    assert forbidden.status_code == 403

    updated = client.patch(
        f"/api/v1/departments/{dept_id}",
        headers={"Authorization": "Bearer tok-admin"},
        json={"department_name": "Student Counseling", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["department_name"] == "Student Counseling"
    assert updated.json()["is_active"] is False


def test_coordinator_consent_request_pending_then_student_grants_and_plan_approves(
    feature02_client,
) -> None:
    client, session = feature02_client
    case = _seed_case(session)

    dept = client.post(
        "/api/v1/departments",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "department_code": "financial_aid",
            "department_name": "Financial Aid",
            "description": "Tuition extension grants.",
        },
    ).json()
    client.post(
        f"/api/v1/departments/{dept['id']}/access-rules",
        headers={"Authorization": "Bearer tok-admin"},
        json={
            "role": "department_officer",
            "information_category": "financial_information",
            "permitted_purposes": ["scholarship_assistance"],
        },
    )

    # Coordinator requests consent -> creates PENDING record, does NOT authorize sharing
    req_resp = client.post(
        f"/api/v1/cases/{case.id}/consent-requests",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "coordinator_note": "Please confirm Financial Aid review scope.",
            "requested_scopes": [
                {
                    "department_code": "financial_aid",
                    "information_category": "financial_information",
                    "permitted_purposes": ["scholarship_assistance"],
                    "is_granted": True,
                }
            ],
        },
    )
    assert req_resp.status_code == 201
    consent = req_resp.json()
    assert consent["consent_status"] == "pending"
    assert consent["granted_at"] is None
    assert consent["scopes"][0]["is_granted"] is False

    # Pending plan is awaiting_consent and CANNOT be approved
    pending_plan = client.post(
        f"/api/v1/cases/{case.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": dept["id"],
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information"],
                }
            ]
        },
    )
    assert pending_plan.status_code == 201
    assert pending_plan.json()["plan_status"] == "awaiting_consent"

    blocked_approve = client.post(
        f"/api/v1/sharing-plans/{pending_plan.json()['id']}/approve",
        headers={"Authorization": "Bearer tok-coord"},
        json={"approval_note": "Attempt while pending"},
    )
    assert blocked_approve.status_code == 409
    assert blocked_approve.json()["error"]["code"] == "invalid_case_state"

    # Student explicitly grants consent
    grant_resp = client.patch(
        f"/api/v1/cases/{case.id}/consents/{consent['id']}",
        headers={"Authorization": "Bearer tok-student"},
        json={
            "consent_status": "granted",
            "scopes": [
                {
                    "department_code": "financial_aid",
                    "information_category": "financial_information",
                    "permitted_purposes": ["scholarship_assistance"],
                    "is_granted": True,
                }
            ],
        },
    )
    assert grant_resp.status_code == 200
    assert grant_resp.json()["consent_status"] == "granted"
    assert grant_resp.json()["granted_at"] is not None

    # Re-evaluate and approve plan
    valid_plan = client.post(
        f"/api/v1/cases/{case.id}/sharing-plans",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "requests": [
                {
                    "department_id": dept["id"],
                    "requested_purpose": "scholarship_assistance",
                    "requested_categories": ["financial_information"],
                }
            ]
        },
    )
    assert valid_plan.status_code == 201
    assert valid_plan.json()["plan_status"] == "fully_authorized"

    approved_resp = client.post(
        f"/api/v1/sharing-plans/{valid_plan.json()['id']}/approve",
        headers={"Authorization": "Bearer tok-coord"},
        json={"approval_note": "Verified consent and department scopes."},
    )
    assert approved_resp.status_code == 200
    assert approved_resp.json()["approved_at"] is not None
    assert approved_resp.json()["approved_by"] == "coordinator:bearer-token"
    assert approved_resp.json()["approval_note"] == "Verified consent and department scopes."


def test_case_documents_request_upload_and_verification(
    feature02_client, tmp_path, monkeypatch
) -> None:
    import app.services.document_workflow as doc_wf

    monkeypatch.setattr(doc_wf, "_UPLOAD_ROOT", tmp_path)
    client, session = feature02_client
    case = _seed_case(session)

    req_doc = client.post(
        f"/api/v1/cases/{case.id}/documents/requests",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "title": "Financial Aid Fee Deferral Form",
            "required_for_departments": ["financial_aid"],
        },
    )
    assert req_doc.status_code == 201
    doc_id = req_doc.json()["id"]
    assert req_doc.json()["verification_state"] == "not_provided"

    # Cannot approve before upload
    early_verify = client.post(
        f"/api/v1/cases/{case.id}/documents/{doc_id}/verify",
        headers={"Authorization": "Bearer tok-coord"},
        json={"verification_state": "approved"},
    )
    assert early_verify.status_code == 409

    # Reject empty upload
    empty_up = client.post(
        f"/api/v1/cases/{case.id}/documents",
        headers={"Authorization": "Bearer tok-student"},
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_up.status_code == 422

    # Upload real PDF bytes to fulfill the request
    upload_resp = client.post(
        f"/api/v1/cases/{case.id}/documents",
        headers={"Authorization": "Bearer tok-student"},
        data={"document_id": doc_id, "title": "Financial Aid Fee Deferral Form"},
        files={"file": ("deferral.pdf", b"%PDF-1.4\nsynthetic-content\n", "application/pdf")},
    )
    assert upload_resp.status_code == 201
    assert upload_resp.json()["verification_state"] == "verification_required"
    assert upload_resp.json()["file_name"] == "deferral.pdf"
    assert upload_resp.json()["size_bytes"] > 0

    # Coordinator approves uploaded document
    verified = client.post(
        f"/api/v1/cases/{case.id}/documents/{doc_id}/verify",
        headers={"Authorization": "Bearer tok-coord"},
        json={
            "verification_state": "approved",
            "verification_note": "Checked and matches case.",
        },
    )
    assert verified.status_code == 200
    assert verified.json()["verification_state"] == "approved"
    assert verified.json()["verified_by"] == "coordinator:bearer-token"

    docs_list = client.get(
        f"/api/v1/cases/{case.id}/documents",
        headers={"Authorization": "Bearer tok-coord"},
    )
    assert docs_list.status_code == 200
    assert len(docs_list.json()) == 1
    assert docs_list.json()[0]["verification_state"] == "approved"
