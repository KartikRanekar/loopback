from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.schemas.consent import (
    ExcludedCategoryInfo,
    InformationCategory,
    SharingItemStatusType,
    SharingPlanStatusType,
)


@dataclass(frozen=True)
class PolicyRuleInput:
    policy_version: str
    information_category: str
    department_code: str | None
    purpose: str | None
    effect: str
    reason: str
    is_active: bool = True


@dataclass(frozen=True)
class AccessRuleInput:
    role: str
    information_category: str
    permitted_purposes: list[str]
    is_active: bool = True


@dataclass(frozen=True)
class ConsentScopeInputData:
    department_code: str
    information_category: str
    permitted_purposes: list[str]
    is_granted: bool


@dataclass(frozen=True)
class ConsentInputData:
    id: str
    consent_status: str
    granted_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None
    scopes: list[ConsentScopeInputData]


@dataclass(frozen=True)
class DepartmentPolicyDecision:
    authorization_status: SharingItemStatusType
    allowed_categories: list[InformationCategory]
    excluded_categories: list[ExcludedCategoryInfo]
    filtered_payload: dict[str, Any]
    blocked_reasons: list[str]
    policy_version: str
    evaluated_at: datetime


CATEGORY_KEYWORDS: dict[InformationCategory, tuple[str, ...]] = {
    "financial_information": (
        "tuition",
        "fee",
        "financial aid",
        "scholarship",
        "grant",
        "billing",
        "disbursement",
        "loan",
        "payment",
    ),
    "academic_information": (
        "course",
        "exam",
        "grade",
        "credit",
        "gpa",
        "enrollment",
        "major",
        "advising",
        "semester",
        "term",
    ),
    "attendance": ("attendance", "absent", "absence", "missed class", "leave"),
    "identity": ("student id", "name", "program", "year", "undergraduate", "graduate"),
    "contact_information": ("email", "phone", "address", "contact"),
}


def extract_verified_case_categories(
    *,
    case_status: str,
    extracted_data: dict[str, Any],
    reviewed_data: dict[str, Any] | None,
) -> dict[InformationCategory, Any]:
    """Build categorized verified case data without inventing absent fields."""
    if case_status != "approved_for_feature_02":
        return {}

    source = reviewed_data if reviewed_data is not None else extracted_data
    categories: dict[InformationCategory, Any] = {}

    problem_summary = str(source.get("problem_summary") or "").strip()
    support_reqs = list(source.get("support_requirements") or [])
    if problem_summary or support_reqs:
        categories["support_requirements"] = {
            "problem_summary": problem_summary,
            "support_requirements": [
                {
                    "requirement": item.get("requirement"),
                    "evidence_quote": item.get("evidence_quote"),
                }
                for item in support_reqs
                if isinstance(item, dict)
            ],
        }

    confirmed_facts = list(source.get("confirmed_facts") or [])
    relevant_deadlines = list(source.get("relevant_deadlines") or [])
    if confirmed_facts or relevant_deadlines:
        categories["relevant_evidence"] = {
            "confirmed_facts": [
                {
                    "fact": item.get("fact"),
                    "evidence_quote": item.get("evidence_quote"),
                }
                for item in confirmed_facts
                if isinstance(item, dict)
            ],
            "relevant_deadlines": [
                {
                    "original_deadline_wording": item.get("original_deadline_wording"),
                    "normalized_date": item.get("normalized_date"),
                    "evidence_quote": item.get("evidence_quote"),
                }
                for item in relevant_deadlines
                if isinstance(item, dict)
            ],
        }

    # Check if optional verified facts explicitly carry domain-specific statements
    # (never fabricated; only extracted when explicitly present in verified facts).
    fact_texts = [
        str(item.get("fact") or "").strip()
        for item in confirmed_facts
        if isinstance(item, dict) and str(item.get("fact") or "").strip()
    ]
    for cat, keywords in CATEGORY_KEYWORDS.items():
        matched = [
            text
            for text in fact_texts
            if any(kw in text.lower() for kw in keywords)
        ]
        if matched:
            categories[cat] = {"verified_facts": matched}

    return categories


def _is_consent_temporally_blocked(
    consent: ConsentInputData, now: datetime
) -> str | None:
    if consent.consent_status == "revoked" or consent.revoked_at is not None:
        return "Student consent has been revoked."
    if consent.consent_status == "expired":
        return "Student consent has expired."
    if consent.expires_at is not None:
        expires_utc = (
            consent.expires_at.replace(tzinfo=UTC)
            if consent.expires_at.tzinfo is None
            else consent.expires_at.astimezone(UTC)
        )
        if expires_utc <= now:
            return "Student consent expired before policy evaluation."
    return None


def evaluate_department_sharing(
    *,
    case_status: str,
    verified_case_categories: dict[InformationCategory, Any],
    consent: ConsentInputData | None,
    department_code: str,
    department_active: bool,
    access_rules: list[AccessRuleInput],
    requested_purpose: str,
    requested_categories: list[InformationCategory],
    institutional_policies: list[PolicyRuleInput],
    policy_version: str,
    evaluated_at: datetime | None = None,
) -> DepartmentPolicyDecision:
    """Deterministic, server-side Feature 02 policy engine.

    Never delegates authorization to an LLM or infers consent across departments.
    """
    now = evaluated_at or datetime.now(UTC)
    purpose_norm = requested_purpose.strip().lower()
    dept_norm = department_code.strip().lower()

    allowed: list[InformationCategory] = []
    excluded: list[ExcludedCategoryInfo] = []
    blocked_reasons: list[str] = []
    filtered_payload: dict[str, Any] = {}

    if case_status != "approved_for_feature_02":
        reason = "Case is not approved for Feature 02 information sharing."
        return DepartmentPolicyDecision(
            authorization_status="blocked",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    if not department_active:
        reason = f"Department '{dept_norm}' is inactive."
        return DepartmentPolicyDecision(
            authorization_status="blocked",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    if consent is None:
        reason = "No student consent record exists for this case."
        return DepartmentPolicyDecision(
            authorization_status="awaiting_consent",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    temporal_block = _is_consent_temporally_blocked(consent, now)
    if temporal_block is not None:
        return DepartmentPolicyDecision(
            authorization_status="blocked",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=temporal_block)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[temporal_block],
            policy_version=policy_version,
            evaluated_at=now,
        )

    if consent.consent_status == "denied":
        reason = "Student explicitly denied consent for information sharing."
        return DepartmentPolicyDecision(
            authorization_status="blocked",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    if consent.consent_status in {"pending", "incomplete"}:
        reason = (
            f"Student consent status is '{consent.consent_status}' "
            "and does not authorize disclosure."
        )
        return DepartmentPolicyDecision(
            authorization_status="awaiting_consent",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    if consent.consent_status not in {"granted", "partially_granted"}:
        reason = f"Consent status '{consent.consent_status}' is not eligible for disclosure."
        return DepartmentPolicyDecision(
            authorization_status="blocked",
            allowed_categories=[],
            excluded_categories=[
                ExcludedCategoryInfo(category=cat, reason=reason)
                for cat in requested_categories
            ],
            filtered_payload={},
            blocked_reasons=[reason],
            policy_version=policy_version,
            evaluated_at=now,
        )

    has_any_missing_consent = False
    has_any_policy_or_rbac_block = False

    for category in requested_categories:
        # Check 7: Department RBAC access rules (role = department_officer)
        matching_rbac = [
            rule
            for rule in access_rules
            if rule.is_active
            and rule.role == "department_officer"
            and rule.information_category == category
            and purpose_norm in [p.strip().lower() for p in rule.permitted_purposes]
        ]
        if not matching_rbac:
            reason = (
                f"Department '{dept_norm}' lacks RBAC access permission for "
                f"'{category}' under purpose '{purpose_norm}'."
            )
            excluded.append(ExcludedCategoryInfo(category=category, reason=reason))
            has_any_policy_or_rbac_block = True
            continue

        # Check 8: Institutional policy restrictions
        denying_policies = [
            pol
            for pol in institutional_policies
            if pol.is_active
            and pol.effect == "deny"
            and pol.information_category == category
            and (pol.department_code is None or pol.department_code.lower() == dept_norm)
            and (pol.purpose is None or pol.purpose.lower() == purpose_norm)
        ]
        if denying_policies:
            reason = f"Denied by institutional policy: {denying_policies[0].reason}"
            excluded.append(ExcludedCategoryInfo(category=category, reason=reason))
            has_any_policy_or_rbac_block = True
            continue

        # Check 3, 4, 5: Explicit student consent scope for this department/category/purpose
        matching_scopes = [
            sc
            for sc in consent.scopes
            if sc.department_code.lower() == dept_norm
            and sc.information_category == category
            and sc.is_granted
            and purpose_norm in [p.strip().lower() for p in sc.permitted_purposes]
        ]
        if not matching_scopes:
            reason = (
                f"Student consent does not grant '{dept_norm}' access to '{category}' "
                f"for purpose '{purpose_norm}'."
            )
            excluded.append(ExcludedCategoryInfo(category=category, reason=reason))
            has_any_missing_consent = True
            continue

        # Check 9: Is requested information actually present in verified case?
        if category not in verified_case_categories:
            reason = (
                f"No verified '{category}' information is present in the approved case."
            )
            excluded.append(ExcludedCategoryInfo(category=category, reason=reason))
            continue

        allowed.append(category)
        filtered_payload[category] = verified_case_categories[category]

    if not allowed:
        if has_any_missing_consent and not has_any_policy_or_rbac_block:
            status_val: SharingItemStatusType = "awaiting_consent"
        else:
            status_val = "blocked"
        blocked_reasons = [item.reason for item in excluded]
    elif len(allowed) < len(requested_categories):
        status_val = "partially_authorized"
        blocked_reasons = [item.reason for item in excluded]
    else:
        status_val = "authorized"

    return DepartmentPolicyDecision(
        authorization_status=status_val,
        allowed_categories=allowed,
        excluded_categories=excluded,
        filtered_payload=filtered_payload,
        blocked_reasons=blocked_reasons,
        policy_version=policy_version,
        evaluated_at=now,
    )


def compute_overall_plan_status(
    item_statuses: list[SharingItemStatusType],
) -> SharingPlanStatusType:
    if not item_statuses:
        return "blocked"
    if all(st == "authorized" for st in item_statuses):
        return "fully_authorized"
    if any(st in {"authorized", "partially_authorized"} for st in item_statuses):
        return "partially_authorized"
    if all(st == "awaiting_consent" for st in item_statuses):
        return "awaiting_consent"
    return "blocked"
