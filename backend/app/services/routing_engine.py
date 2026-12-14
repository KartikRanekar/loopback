from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.db.models import Case
from app.db.models_consent import Consent, Department, SharingPlan, SharingPlanItem
from app.schemas.routing import (
    DepartmentRoutingNodeSchema,
    RoutingPolicyEvidence,
    RoutingRoleType,
    SharingReadinessType,
)
from app.services.routing_rag import RagRetrievalResult

_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "have",
        "been",
        "need",
        "needs",
        "student",
        "support",
        "help",
        "case",
        "request",
        "requests",
        "due",
        "before",
        "after",
        "about",
        "they",
        "their",
        "will",
        "would",
        "could",
    }
)


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {w for w in words if w not in _STOPWORDS}


@dataclass(frozen=True)
class RoutingEvaluationResult:
    nodes: list[DepartmentRoutingNodeSchema]
    verified_requirements: list[str]
    validation_status: str
    blocking_reasons: list[str]
    directory_freshness: str


def compute_directory_freshness(departments: list[Department]) -> str:
    if not departments:
        return "No departments configured"
    latest = max(
        (
            d.updated_at.replace(tzinfo=UTC)
            if d.updated_at.tzinfo is None
            else d.updated_at.astimezone(UTC)
        )
        for d in departments
    )
    return f"Directory updated {latest.strftime('%Y-%m-%d %H:%M UTC')} ({len(departments)} dept)"


def is_consent_currently_valid(
    consent: Consent | None, now: datetime | None = None
) -> tuple[bool, str | None]:
    if consent is None:
        return False, "No student consent record exists for this case."
    if consent.consent_status == "revoked" or consent.revoked_at is not None:
        return False, "Student consent has been revoked."
    if consent.consent_status == "denied":
        return False, "Student explicitly denied consent."
    if consent.consent_status == "expired":
        return False, "Student consent has expired."
    if consent.consent_status not in {"granted", "partially_granted"}:
        return False, f"Student consent status is '{consent.consent_status}'."
    check_now = now or datetime.now(UTC)
    if consent.expires_at is not None:
        exp_utc = (
            consent.expires_at.replace(tzinfo=UTC)
            if consent.expires_at.tzinfo is None
            else consent.expires_at.astimezone(UTC)
        )
        if exp_utc <= check_now:
            return False, "Student consent has expired."
    return True, None


def evaluate_department_routing(
    *,
    case: Case,
    departments: list[Department],
    latest_sharing_plan: SharingPlan | None,
    latest_consent: Consent | None,
    rag_result: RagRetrievalResult,
) -> RoutingEvaluationResult:
    """Deterministic multi-team department matching grounded in PostgreSQL & Feature 02."""
    effective: dict[str, Any] = case.reviewed_data or case.extracted_data or {}
    raw_reqs = effective.get("support_requirements") or []
    verified_reqs = [
        str(item.get("requirement") or "").strip()
        for item in raw_reqs
        if isinstance(item, dict) and str(item.get("requirement") or "").strip()
    ]
    raw_facts = effective.get("confirmed_facts") or []
    fact_texts = [
        str(item.get("fact") or "").strip()
        for item in raw_facts
        if isinstance(item, dict) and str(item.get("fact") or "").strip()
    ]
    problem_summary = str(effective.get("problem_summary") or "").strip()

    blocking_reasons: list[str] = []
    if case.status != "approved_for_feature_02":
        blocking_reasons.append(
            f"Case must be approved in Stage 1 (current status: '{case.status}')."
        )

    active_departments = [d for d in departments if d.is_active]
    freshness = compute_directory_freshness(active_departments)
    if not active_departments:
        blocking_reasons.append(
            "No active departments are registered in the institutional directory."
        )

    if latest_sharing_plan is None:
        blocking_reasons.append(
            "No Feature 02 sharing plan has been evaluated for this case."
        )
    else:
        if latest_sharing_plan.approved_at is None:
            blocking_reasons.append(
                "Feature 02 permission sharing plan has not been approved by a coordinator."
            )
        if latest_sharing_plan.plan_status not in {
            "fully_authorized",
            "partially_authorized",
        }:
            blocking_reasons.append(
                f"Feature 02 sharing plan status is '{latest_sharing_plan.plan_status}'."
            )

    consent_ok, consent_reason = is_consent_currently_valid(latest_consent)
    if not consent_ok and consent_reason:
        blocking_reasons.append(consent_reason)

    plan_items_by_dept: dict[Any, SharingPlanItem] = {}
    if latest_sharing_plan is not None:
        plan_items_by_dept = {
            item.department_id: item for item in (latest_sharing_plan.items or [])
        }

    req_tokens_list = [(req, _tokenize(req)) for req in verified_reqs]
    case_tokens = _tokenize(" ".join([problem_summary, *verified_reqs, *fact_texts]))

    scored_candidates: list[
        tuple[int, int, Department, SharingPlanItem | None, str, list[str]]
    ] = []
    for dept in active_departments:
        plan_item = plan_items_by_dept.get(dept.id)
        dept_text_parts = [
            dept.department_name,
            dept.department_code.replace("_", " "),
            dept.description,
        ]
        for rule in dept.access_rules or []:
            if rule.is_active:
                dept_text_parts.append(rule.information_category.replace("_", " "))
                dept_text_parts.extend(p.replace("_", " ") for p in (rule.permitted_purposes or []))
        if plan_item is not None:
            dept_text_parts.append(plan_item.requested_purpose.replace("_", " "))
            dept_text_parts.extend(
                c.replace("_", " ") for c in (plan_item.permitted_categories or [])
            )

        dept_tokens = _tokenize(" ".join(dept_text_parts))

        best_req = (
            verified_reqs[0]
            if verified_reqs
            else (problem_summary or "Student support coordination")
        )
        best_overlap = 0
        for req_text, r_tokens in req_tokens_list:
            overlap = len(r_tokens & dept_tokens)
            if overlap > best_overlap:
                best_overlap = overlap
                best_req = req_text

        total_overlap = len(case_tokens & dept_tokens)
        is_authorized_in_plan = (
            plan_item is not None
            and plan_item.authorization_status in {"authorized", "partially_authorized"}
            and latest_sharing_plan is not None
            and latest_sharing_plan.approved_at is not None
            and consent_ok
        )
        matched_keywords = sorted(case_tokens & dept_tokens)[:6]
        # Rank authorized & relevant departments ahead of blocked/unrelated ones
        auth_rank = 2 if is_authorized_in_plan else (1 if plan_item is not None else 0)
        scored_candidates.append(
            (auth_rank, best_overlap + total_overlap, dept, plan_item, best_req, matched_keywords)
        )

    scored_candidates.sort(key=lambda x: (-x[0], -x[1], x[2].department_name.lower()))

    nodes: list[DepartmentRoutingNodeSchema] = []
    has_primary = False
    for idx, (_auth_rank, overlap_score, dept, plan_item, best_req, matched_kw) in enumerate(
        scored_candidates, start=1
    ):
        if plan_item is None:
            readiness: SharingReadinessType = "blocked"
            permitted_info: list[str] = []
            plan_reason = "Department was not included in the approved Feature 02 sharing plan."
        elif (
            not consent_ok
            or latest_sharing_plan is None
            or latest_sharing_plan.approved_at is None
        ):
            readiness = "blocked"
            permitted_info = []
            plan_reason = consent_reason or "Feature 02 sharing plan is not approved."
        elif plan_item.authorization_status == "authorized":
            readiness = "ready"
            permitted_info = [c.replace("_", " ") for c in (plan_item.permitted_categories or [])]
            plan_reason = (
                f"Authorized in approved Feature 02 sharing plan for purpose "
                f"'{plan_item.requested_purpose.replace('_', ' ')}'."
            )
        elif plan_item.authorization_status == "partially_authorized":
            readiness = "partial"
            permitted_info = [c.replace("_", " ") for c in (plan_item.permitted_categories or [])]
            plan_reason = (
                "Partially authorized in Feature 02 sharing plan; restricted categories excluded."
            )
        else:
            readiness = "blocked"
            permitted_info = []
            plan_reason = (
                "; ".join(plan_item.blocked_reasons or [])
                or "Blocked by Feature 02 consent/RBAC rules."
            )

        if readiness in {"ready", "partial"} and not has_primary:
            role: RoutingRoleType = "primary"
            has_primary = True
        elif readiness in {"ready", "partial"} and overlap_score > 0:
            role = "supporting"
        elif readiness == "blocked" and overlap_score > 0:
            role = "conditional"
        else:
            role = "alternative"

        kw_note = (
            f"Matched capability keywords: {', '.join(matched_kw)}."
            if matched_kw
            else "Evaluated against institutional directory scope."
        )
        rationale = f"{plan_reason} {kw_note}".strip()

        active_rules = [r for r in (dept.access_rules or []) if r.is_active]
        policy_ev: list[RoutingPolicyEvidence] = list(
            rag_result.evidence_by_department.get(dept.department_code, [])
        )
        if active_rules:
            rule_summary = "; ".join(
                f"{r.role}: {r.information_category} ({', '.join(r.permitted_purposes)})"
                for r in active_rules[:4]
            )
            policy_ev.append(
                RoutingPolicyEvidence(
                    sourceDocument="Institutional Directory RBAC Rules (PostgreSQL)",
                    section=dept.department_code,
                    excerpt=rule_summary,
                )
            )
        elif not policy_ev:
            policy_ev.append(
                RoutingPolicyEvidence(
                    sourceDocument="Institutional Directory Record (PostgreSQL)",
                    section=dept.department_code,
                    excerpt=dept.description[:300],
                )
            )

        proposed_task = (
            f"Coordinate with {dept.department_name} regarding: {best_req}"
            if readiness in {"ready", "partial"}
            else (
                f"Await consent/RBAC authorization before involving "
                f"{dept.department_name} for: {best_req}"
            )
        )
        if plan_item and plan_item.coordinator_note:
            proposed_task = f"{proposed_task} (Note: {plan_item.coordinator_note})"

        nodes.append(
            DepartmentRoutingNodeSchema(
                id=str(dept.id),
                departmentName=dept.department_name,
                role=role,
                priorityRank=idx,
                selectionRationale=rationale,
                requirementAddressed=best_req,
                proposedTask=proposed_task,
                permittedInformation=permitted_info,
                policyEvidence=policy_ev,
                availability=(
                    "Active in institutional directory (real-time slot integration not configured)"
                ),
                assignedOwner=None,
                dependencies=[],
                alternativeRouting=None,
                sharingReadiness=readiness,
                includedInPlan=(
                    readiness in {"ready", "partial"} and role in {"primary", "supporting"}
                ),
            )
        )

    ready_nodes = [n for n in nodes if n.sharingReadiness in {"ready", "partial"}]
    if not ready_nodes and not blocking_reasons:
        blocking_reasons.append(
            "No active departments are authorized for information sharing on this case."
        )

    validation_status = "passed" if not blocking_reasons else "blocked"
    return RoutingEvaluationResult(
        nodes=nodes,
        verified_requirements=verified_reqs,
        validation_status=validation_status,
        blocking_reasons=blocking_reasons,
        directory_freshness=freshness,
    )
