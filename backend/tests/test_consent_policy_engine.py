from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.services.consent_policy_engine import (
    AccessRuleInput,
    ConsentInputData,
    ConsentScopeInputData,
    PolicyRuleInput,
    compute_overall_plan_status,
    evaluate_department_sharing,
    extract_verified_case_categories,
)

_VERIFIED_EXTRACTION = {
    "is_support_related": True,
    "input_clarity": "clear",
    "problem_summary": "Student needs tuition extension and academic leave coordination.",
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
            "fact": "Student missed two weeks of attendance due to medical leave",
            "evidence_quote": "missed two weeks of attendance",
        },
        {
            "fact": "Student ID is registered in undergraduate program",
            "evidence_quote": "undergraduate program",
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
}


def _verified_categories():
    return extract_verified_case_categories(
        case_status="approved_for_feature_02",
        extracted_data=_VERIFIED_EXTRACTION,
        reviewed_data=None,
    )


def _fin_aid_rules() -> list[AccessRuleInput]:
    return [
        AccessRuleInput(
            role="department_officer",
            information_category="financial_information",
            permitted_purposes=["scholarship_assistance", "tuition_extension"],
        ),
        AccessRuleInput(
            role="department_officer",
            information_category="identity",
            permitted_purposes=["scholarship_assistance", "tuition_extension"],
        ),
        AccessRuleInput(
            role="department_officer",
            information_category="attendance",
            permitted_purposes=["scholarship_assistance"],
        ),
        AccessRuleInput(
            role="department_officer",
            information_category="support_requirements",
            permitted_purposes=["scholarship_assistance"],
        ),
    ]


def test_valid_consent_authorizes_requested_categories() -> None:
    now = datetime.now(UTC)
    consent = ConsentInputData(
        id="c1",
        consent_status="granted",
        granted_at=now - timedelta(minutes=5),
        expires_at=now + timedelta(days=30),
        revoked_at=None,
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="identity",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
        ],
    )

    decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=consent,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information", "identity"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )

    assert decision.authorization_status == "authorized"
    assert decision.allowed_categories == ["financial_information", "identity"]
    assert set(decision.filtered_payload.keys()) == {"financial_information", "identity"}
    assert decision.excluded_categories == []


def test_consent_for_one_department_does_not_leak_to_another() -> None:
    now = datetime.now(UTC)
    consent = ConsentInputData(
        id="c1",
        consent_status="granted",
        granted_at=now,
        expires_at=now + timedelta(days=7),
        revoked_at=None,
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["fee_hold"],
                is_granted=True,
            )
        ],
    )

    decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=consent,
        department_code="student_accounts",
        department_active=True,
        access_rules=[
            AccessRuleInput(
                role="department_officer",
                information_category="financial_information",
                permitted_purposes=["fee_hold"],
            )
        ],
        requested_purpose="fee_hold",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )

    assert decision.authorization_status == "awaiting_consent"
    assert decision.allowed_categories == []
    assert decision.filtered_payload == {}


def test_partial_category_consent_excludes_unauthorized_fields() -> None:
    now = datetime.now(UTC)
    consent = ConsentInputData(
        id="c1",
        consent_status="partially_granted",
        granted_at=now,
        expires_at=now + timedelta(days=10),
        revoked_at=None,
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="identity",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="attendance",
                permitted_purposes=["scholarship_assistance"],
                is_granted=False,
            ),
        ],
    )

    decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=consent,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=[
            "financial_information",
            "identity",
            "attendance",
            "support_requirements",
        ],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )

    assert decision.authorization_status == "partially_authorized"
    assert decision.allowed_categories == ["financial_information", "identity"]
    assert set(decision.filtered_payload.keys()) == {"financial_information", "identity"}
    assert "attendance" not in decision.filtered_payload
    assert "support_requirements" not in decision.filtered_payload
    assert {ex.category for ex in decision.excluded_categories} == {
        "attendance",
        "support_requirements",
    }


def test_revoked_and_expired_consents_block_disclosure() -> None:
    now = datetime.now(UTC)
    revoked = ConsentInputData(
        id="c-rev",
        consent_status="revoked",
        granted_at=now - timedelta(days=2),
        expires_at=now + timedelta(days=5),
        revoked_at=now - timedelta(minutes=1),
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            )
        ],
    )
    rev_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=revoked,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert rev_decision.authorization_status == "blocked"
    assert rev_decision.filtered_payload == {}

    expired = ConsentInputData(
        id="c-exp",
        consent_status="granted",
        granted_at=now - timedelta(days=10),
        expires_at=now - timedelta(seconds=1),
        revoked_at=None,
        scopes=revoked.scopes,
    )
    exp_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=expired,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert exp_decision.authorization_status == "blocked"
    assert exp_decision.filtered_payload == {}


def test_missing_and_incomplete_consent_mark_awaiting_consent() -> None:
    now = datetime.now(UTC)
    missing_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=None,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert missing_decision.authorization_status == "awaiting_consent"
    assert missing_decision.filtered_payload == {}

    incomplete_consent = ConsentInputData(
        id="c-inc",
        consent_status="incomplete",
        granted_at=None,
        expires_at=None,
        revoked_at=None,
        scopes=[],
    )
    inc_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=incomplete_consent,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert inc_decision.authorization_status == "awaiting_consent"
    assert inc_decision.filtered_payload == {}


def test_missing_rbac_and_institutional_policy_deny_block_disclosure() -> None:
    now = datetime.now(UTC)
    consent = ConsentInputData(
        id="c1",
        consent_status="granted",
        granted_at=now,
        expires_at=now + timedelta(days=5),
        revoked_at=None,
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="attendance",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
                is_granted=True,
            ),
        ],
    )

    # 1. No RBAC rule for attendance
    rbac_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=consent,
        department_code="financial_aid",
        department_active=True,
        access_rules=[
            AccessRuleInput(
                role="department_officer",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
            )
        ],
        requested_purpose="scholarship_assistance",
        requested_categories=["attendance"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert rbac_decision.authorization_status == "blocked"
    assert rbac_decision.filtered_payload == {}

    # 2. Institutional policy denies attendance even with RBAC + student consent
    policy_decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=consent,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["attendance"],
        institutional_policies=[
            PolicyRuleInput(
                policy_version="consent-policy-v1.0.0",
                information_category="attendance",
                department_code="financial_aid",
                purpose=None,
                effect="deny",
                reason="Attendance records require Registrar-only escalation.",
            )
        ],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert policy_decision.authorization_status == "blocked"
    assert "Registrar-only escalation" in policy_decision.blocked_reasons[0]


def test_compute_overall_plan_status() -> None:
    assert compute_overall_plan_status(["authorized", "authorized"]) == "fully_authorized"
    assert (
        compute_overall_plan_status(["authorized", "blocked"]) == "partially_authorized"
    )
    assert (
        compute_overall_plan_status(["awaiting_consent", "awaiting_consent"])
        == "awaiting_consent"
    )
    assert compute_overall_plan_status(["blocked"]) == "blocked"


def test_denied_consent_explicitly_blocks_sharing() -> None:
    now = datetime.now(UTC)
    denied = ConsentInputData(
        id="c-denied",
        consent_status="denied",
        granted_at=None,
        expires_at=now + timedelta(days=5),
        revoked_at=None,
        scopes=[
            ConsentScopeInputData(
                department_code="financial_aid",
                information_category="financial_information",
                permitted_purposes=["scholarship_assistance"],
                is_granted=False,
            )
        ],
    )
    decision = evaluate_department_sharing(
        case_status="approved_for_feature_02",
        verified_case_categories=_verified_categories(),
        consent=denied,
        department_code="financial_aid",
        department_active=True,
        access_rules=_fin_aid_rules(),
        requested_purpose="scholarship_assistance",
        requested_categories=["financial_information"],
        institutional_policies=[],
        policy_version="consent-policy-v1.0.0",
        evaluated_at=now,
    )
    assert decision.authorization_status == "blocked"
    assert decision.filtered_payload == {}
    assert "denied" in decision.blocked_reasons[0].lower()
