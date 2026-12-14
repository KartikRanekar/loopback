"""End-to-end tests of the simplified journey against a real, migrated PostgreSQL database.

Only the LLM transport and the email provider are replaced. Output validation, access rules,
locking, constraints and persistence are the production code.
"""

from __future__ import annotations

import asyncio
import copy
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.v1.endpoints.journey import get_journey_engine
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity
from app.db.models_consent import Department, InstitutionalPolicy, SharingPlan, SharingPlanItem
from app.db.models_follow_through import DepartmentalHandoff
from app.db.models_journey import (
    JourneyAction,
    JourneyEmailDelivery,
    JourneyOutcome,
    JourneyRoadmap,
    JourneySharingDepartment,
    JourneySharingPlan,
)
from app.db.models_routing import SupportPlan, SupportPlanTask
from app.db.session import build_asyncpg_engine_config, get_db_session
from app.main import app
from app.services import journey_workflow
from app.services.email_provider import EmailDeliveryResult
from app.services.journey_engine import JourneyEngine

FACTS = {
    "grade": "Student is in Grade 9 at Demo School",
    "travel": "The daily cost of travelling to school is hard to manage",
    "family": "The family is facing temporary financial difficulties",
    "lessons": "Student has missed several lessons in recent weeks",
}
STUDENT = {"Authorization": "Bearer tok-asha"}
OTHER_STUDENT = {"Authorization": "Bearer tok-ravi"}
COORDINATOR = {"Authorization": "Bearer tok-coord"}
TRANSPORT = {"Authorization": "Bearer tok-transport"}
FINANCE = {"Authorization": "Bearer tok-finance"}


def _recommendation(code: str) -> dict[str, str]:
    return {
        "department_code": code,
        "why_relevant": "It matches a need described in this case.",
        "problem_addressed": "One of the difficulties described in the case.",
        "assistance": "It can review the options available.",
        "explanation": "This team can look at your situation with you.",
    }


def _proposal(code: str, *fact_ids: str) -> dict[str, Any]:
    return {
        "department_code": code,
        "expected_help": "Review the situation and explain the options.",
        "facts": [
            {
                "fact_id": f"F{n}",
                "why_relevant": "The team needs this to understand the request.",
                "needed": f"F{n}" in fact_ids,
            }
            for n in range(1, 5)
        ],
    }


def _action(key: str, code: str, days: int, *depends_on: str) -> dict[str, Any]:
    return {
        "action_key": key,
        "department_code": code,
        "title": "Review support options",
        "description": "The team will review the request and explain the options.",
        "why_needed": "The team needs to understand the request first.",
        "how_it_helps": "It shows you which options may fit your situation.",
        "expected_outcome": "A clear explanation of the options to consider.",
        "deliverable": "A short written summary of options.",
        "estimated_days": days,
        "depends_on": list(depends_on),
    }


class FakeEngine(JourneyEngine):
    """Production validation and retry logic over scripted model replies."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.calls: list[str] = []
        self.prompts: dict[str, str] = {}
        self.fail = False
        self.replies: dict[str, Any] = {
            "department_recommendations": {
                "recommendations": [
                    _recommendation(c) for c in ("finance", "transport", "academic")
                ]
            },
            # F1 grade, F2 travel, F3 family, F4 lessons
            "sharing_proposals": {
                "departments": [
                    _proposal("finance", "F3"),
                    _proposal("transport", "F2"),
                    _proposal("academic", "F1", "F4"),
                ]
            },
            "support_roadmap": {
                "problem_statement": "Travel costs are making it hard to attend school.",
                "expected_outcome": "A coordinated plan that aims to help you attend regularly.",
                "actions": [
                    _action("a2", "transport", 3, "a1"),
                    _action("a1", "finance", 5),
                    _action("a3", "academic", 2),
                ],
            },
            "student_outcome": {
                "problem": "Travel costs have made it hard for you to attend school.",
                "support_pathway": "The teams will review your situation and work together.",
                "next_steps": ["Wait for the first team to contact you."],
                "good_to_know": ["Each team makes its own decision."],
            },
        }

    def _build_client(self) -> tuple[Any, str]:
        if self.fail:
            raise AppError(code="llm_unavailable", message="down", status_code=503)
        return None, "fake-model"

    async def _call_groq_once(self, *, schema_name: str, messages: Any, schema: Any, **_: Any):
        self.calls.append(schema_name)
        self.prompts[schema_name] = messages[1]["content"]
        reply = self.replies[schema_name]
        if callable(reply):
            reply = reply(len([c for c in self.calls if c == schema_name]))
        reply = copy.deepcopy(reply)
        # The real provider honours the enum of approved codes; mirror that for proposals.
        if schema_name in {"sharing_proposals", "support_roadmap"}:
            key = "departments" if schema_name == "sharing_proposals" else "actions"
            codes = schema["properties"][key]["items"]["properties"]["department_code"]["enum"]
            reply[key] = [r for r in reply[key] if r["department_code"] in codes]
            if key == "actions":
                present = {r["action_key"] for r in reply[key]}
                for row in reply[key]:
                    row["depends_on"] = [d for d in row["depends_on"] if d in present]
        return reply


class Harness:
    def __init__(self, client: TestClient, sessions: Any, engine: FakeEngine, settings: Settings):
        self.client, self.sessions, self.engine, self.settings = client, sessions, engine, settings
        self.case_id = uuid.uuid4()
        self.departments: dict[str, uuid.UUID] = {}

    def db(self, work: Any) -> Any:
        async def run() -> Any:
            async with self.sessions() as session:
                result = await work(session)
                await session.commit()
                return result

        return asyncio.run(run())

    def scalar(self, statement: Any) -> Any:
        async def work(session: Any) -> Any:
            return (await session.execute(statement)).scalar()

        return self.db(work)

    def count(self, model: Any) -> int:
        return self.scalar(select(func.count()).select_from(model))

    def call(self, path: str = "", body: Any = None, headers: Any = STUDENT, method: str = "POST"):
        return self.client.request(
            method, f"/api/v1/cases/{self.case_id}/journey{path}", json=body, headers=headers
        )

    def state(self, headers: Any = STUDENT) -> dict[str, Any]:
        response = self.call(headers=headers, method="GET")
        assert response.status_code == 200, response.text
        return response.json()

    def ok(self, path: str, body: Any = None, headers: Any = STUDENT) -> dict[str, Any]:
        response = self.call(path, body, headers)
        assert response.status_code == 200, response.text
        return response.json()

    def select(self, *codes: str) -> dict[str, Any]:
        self.ok("/recommendations")
        return self.ok(
            "/sharing-preview", {"departmentIds": [str(self.departments[c]) for c in codes]}
        )

    def decide(self, state: dict[str, Any], **decisions: str) -> dict[str, Any]:
        for code, decision in decisions.items():
            row = self.row(state, code)
            state = self.ok(
                "/sharing-decisions",
                {
                    "departmentId": row["departmentId"],
                    "decision": decision,
                    "proposalHash": row["proposalHash"],
                },
            )
        return state

    def row(self, state: dict[str, Any], code: str) -> dict[str, Any]:
        wanted = str(self.departments[code])
        return next(d for d in state["sharing"]["departments"] if d["departmentId"] == wanted)

    def approve_sharing(self, **decisions: str) -> dict[str, Any]:
        state = self.decide(self.select(*decisions), **decisions)
        return self.ok("/sharing-approval", {"planId": state["sharing"]["planId"]})

    def approve_roadmap(self) -> dict[str, Any]:
        roadmap = self.ok("/roadmap")["roadmap"]
        return self.ok(
            "/roadmap-approval",
            {"roadmapId": roadmap["roadmapId"], "planHash": roadmap["planHash"]},
        )


@pytest.fixture
def journey(postgres_url: str):
    url, connect_args = build_asyncpg_engine_config(postgres_url, db_ssl_mode="disable")
    db_engine = create_async_engine(url, connect_args=connect_args, poolclass=NullPool)
    sessions = async_sessionmaker(db_engine, expire_on_commit=False, autoflush=False)
    settings = Settings(
        _env_file=None,
        app_env="production",
        coordinator_bearer_token="tok-coord",
        department_officer_bearer_token="tok-shared-officer",
        student_access_tokens={"asha": "tok-asha", "ravi": "tok-ravi"},
        department_access_tokens={"transport": "tok-transport", "finance": "tok-finance"},
        llm_model="fake-model",
    )
    engine = FakeEngine(settings)

    async def session_override():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db_session] = session_override
    app.dependency_overrides[get_settings] = lambda: harness.settings
    app.dependency_overrides[get_journey_engine] = lambda: engine
    harness = Harness(TestClient(app), sessions, engine, settings)

    async def seed(session: Any) -> None:
        for table in ("cases", "departments", "institutional_policies"):
            await session.execute(_truncate(table))
        for code, name in (
            ("finance", "Financial Aid"),
            ("transport", "Transport Assistance"),
            ("academic", "Academic Support"),
        ):
            harness.departments[code] = uuid.uuid4()
            session.add(
                Department(
                    id=harness.departments[code],
                    department_code=code,
                    department_name=name,
                    description=f"{name} reviews requests and explains the options.",
                )
            )
        session.add(
            Case(
                id=harness.case_id,
                original_query="I am struggling with travel costs.",
                extracted_data={
                    "problem_summary": "Travel costs and missed lessons.",
                    "confirmed_facts": [
                        {"fact": text, "evidence_quote": text} for text in FACTS.values()
                    ],
                },
                status="approved_for_feature_02",
                model_provider="groq",
                model_name="m",
                prompt_version="v",
                student_actor_id="student:asha",
                student_email="asha@example.com",
            )
        )

    harness.db(seed)
    try:
        yield harness
    finally:
        app.dependency_overrides.clear()
        asyncio.run(db_engine.dispose())


def _truncate(table: str) -> Any:
    from sqlalchemy import text

    return text(f"TRUNCATE {table} CASCADE")


def _code(response: Any) -> str:
    return response.json()["error"]["code"]


# --- Feature 02 ------------------------------------------------------------------------


def test_recommendations_come_from_directory_and_are_generated_once(journey: Harness) -> None:
    first = journey.ok("/recommendations")
    again = journey.ok("/recommendations")
    assert [d["name"] for d in first["sharing"]["departments"]] == [
        "Financial Aid",
        "Transport Assistance",
        "Academic Support",
    ]
    assert first["sharing"]["planId"] == again["sharing"]["planId"]
    assert journey.engine.calls == ["department_recommendations"]
    assert journey.count(JourneySharingPlan) == 1


def test_unknown_department_is_retried_then_refused(journey: Harness) -> None:
    journey.engine.replies["department_recommendations"] = {
        "recommendations": [_recommendation("magic_department")]
    }
    response = journey.call("/recommendations")
    assert response.status_code == 502 and _code(response) == "engine_output_rejected"
    assert len(journey.engine.calls) == 3
    assert journey.count(JourneySharingPlan) == 0


def test_correction_after_first_invalid_reply_is_used(journey: Harness) -> None:
    good = journey.engine.replies["department_recommendations"]
    bad = {"recommendations": [{**_recommendation("finance"), "assistance": "Guaranteed money."}]}
    journey.engine.replies["department_recommendations"] = lambda n: bad if n == 1 else good
    assert len(journey.ok("/recommendations")["sharing"]["departments"]) == 3


def test_malformed_model_reply_is_asked_again(journey: Harness) -> None:
    good = journey.engine.replies["department_recommendations"]

    def reply(attempt: int) -> Any:
        if attempt == 1:
            raise AppError(code="llm_extraction_failed", message="bad json", status_code=502)
        return good

    journey.engine.replies["department_recommendations"] = reply
    assert len(journey.ok("/recommendations")["sharing"]["departments"]) == 3


def test_engine_failure_is_recoverable(journey: Harness) -> None:
    journey.engine.fail = True
    response = journey.call("/recommendations")
    assert response.status_code == 503 and _code(response) == "engine_unavailable"
    assert journey.state()["sharing"] is None
    journey.engine.fail = False
    journey.ok("/recommendations")


def test_each_department_gets_its_own_minimal_preview(journey: Harness) -> None:
    state = journey.select("finance", "transport")
    assert [i["text"] for i in journey.row(state, "finance")["items"]] == [FACTS["family"]]
    assert [i["text"] for i in journey.row(state, "transport")["items"]] == [FACTS["travel"]]
    academic = journey.row(state, "academic")
    assert (academic["selected"], academic["items"], academic["proposalHash"]) == (False, [], None)
    assert "F3" not in json.dumps(state), "internal fact ids stay on the server"


def test_sending_the_whole_case_to_a_department_is_refused(journey: Harness) -> None:
    journey.engine.replies["sharing_proposals"] = {
        "departments": [_proposal("finance", "F1", "F2", "F3", "F4")]
    }
    journey.ok("/recommendations")
    response = journey.call(
        "/sharing-preview", {"departmentIds": [str(journey.departments["finance"])]}
    )
    assert _code(response) == "engine_output_rejected"


def test_identical_sharing_is_reconsidered_once(journey: Harness) -> None:
    good = journey.engine.replies["sharing_proposals"]
    same = {"departments": [_proposal(c, "F2", "F3") for c in ("finance", "transport")]}
    journey.engine.replies["sharing_proposals"] = lambda n: same if n == 1 else good
    state = journey.select("finance", "transport")
    assert journey.row(state, "finance")["items"] != journey.row(state, "transport")["items"]


def test_institutional_deny_rule_removes_information_from_the_proposal(journey: Harness) -> None:
    async def add_rule(session: Any) -> None:
        session.add(
            InstitutionalPolicy(
                policy_version="v1",
                information_category="relevant_evidence",
                department_code="finance",
                effect="deny",
                reason="test",
                created_by="admin",
            )
        )

    journey.db(add_rule)
    journey.ok("/recommendations")
    response = journey.call(
        "/sharing-preview", {"departmentIds": [str(journey.departments["finance"])]}
    )
    assert response.status_code == 409 and _code(response) == "nothing_shareable"
    assert "sharing_proposals" not in journey.engine.calls


def test_changing_selection_keeps_decisions_and_only_prepares_new_departments(
    journey: Harness,
) -> None:
    journey.decide(journey.select("finance"), finance="approved")
    state = journey.select("finance", "transport")
    assert journey.row(state, "finance")["decision"] == "approved"
    assert journey.row(state, "transport")["decision"] == "pending"
    assert journey.engine.calls.count("sharing_proposals") == 2
    assert "Financial Aid" not in journey.engine.prompts["sharing_proposals"]

    state = journey.select("transport")
    assert journey.row(state, "finance")["decision"] == "pending"


def test_decision_must_match_the_proposal_the_student_saw(journey: Harness) -> None:
    state = journey.select("finance")
    response = journey.call(
        "/sharing-decisions",
        {
            "departmentId": journey.row(state, "finance")["departmentId"],
            "decision": "approved",
            "proposalHash": "0" * 64,
        },
    )
    assert response.status_code == 409 and _code(response) == "proposal_changed"


def test_plan_cannot_be_approved_with_open_or_only_refused_decisions(journey: Harness) -> None:
    state = journey.select("finance", "transport")
    plan = {"planId": state["sharing"]["planId"]}
    journey.decide(state, finance="approved")
    assert _code(journey.call("/sharing-approval", plan)) == "decisions_missing"
    journey.decide(state, finance="rejected", transport="rejected")
    assert _code(journey.call("/sharing-approval", plan)) == "nothing_approved"


def test_approval_stores_snapshots_for_approved_departments_only(journey: Harness) -> None:
    state = journey.approve_sharing(finance="rejected", transport="approved")
    assert state["sharing"]["status"] == "approved" and state["sharing"]["approvedAt"]

    async def snapshots(session: Any) -> dict[str, Any]:
        rows = (await session.execute(select(JourneySharingDepartment))).scalars().all()
        return {r.department.department_code: r.approved_snapshot for r in rows}

    stored = journey.db(snapshots)
    assert stored["finance"] is None and stored["academic"] is None
    assert [i["text"] for i in stored["transport"]["items"]] == [FACTS["travel"]]
    assert stored["transport"]["planVersion"] == 1

    journey.ok("/sharing-approval", {"planId": state["sharing"]["planId"]})
    approvals = select(func.count()).where(CaseActivity.event_type == "journey_sharing_approved")
    assert journey.scalar(approvals) == 1


def test_approval_fails_if_the_case_text_no_longer_matches(journey: Harness) -> None:
    state = journey.decide(journey.select("transport"), transport="approved")

    async def edit(session: Any) -> None:
        await session.execute(
            update(Case).values(
                reviewed_data={"problem_summary": "x", "confirmed_facts": [{"fact": "Different"}]}
            )
        )

    journey.db(edit)
    response = journey.call("/sharing-approval", {"planId": state["sharing"]["planId"]})
    assert _code(response) == "proposal_outdated"


def test_changing_choices_withdraws_access_and_keeps_history(journey: Harness) -> None:
    journey.approve_sharing(transport="approved")
    journey.approve_roadmap()
    assert journey.call("/department-view", headers=TRANSPORT, method="GET").status_code == 200
    state = journey.ok("/restart")
    assert state["sharing"]["version"] == 2 and state["sharing"]["status"] == "recommended"
    assert state["roadmap"] is None
    assert journey.call("/department-view", headers=TRANSPORT, method="GET").status_code == 403
    assert journey.count(JourneySharingPlan) == 2 and journey.count(JourneyRoadmap) == 1
    journey.approve_sharing(finance="approved")
    assert journey.ok("/roadmap")["roadmap"]["version"] == 2


# --- Feature 03 ------------------------------------------------------------------------


def test_roadmap_needs_approved_sharing(journey: Harness) -> None:
    journey.select("finance")
    assert _code(journey.call("/roadmap")) == "sharing_not_approved"


def test_roadmap_uses_only_approved_departments_and_information(journey: Harness) -> None:
    journey.approve_sharing(finance="approved", transport="approved", academic="rejected")
    roadmap = journey.ok("/roadmap")["roadmap"]
    assert {a["departmentName"] for a in roadmap["actions"]} == {
        "Financial Aid",
        "Transport Assistance",
    }
    prompt = journey.engine.prompts["support_roadmap"]
    assert FACTS["travel"] in prompt and FACTS["family"] in prompt
    assert FACTS["lessons"] not in prompt and FACTS["grade"] not in prompt
    assert "Academic" not in prompt
    # Dependencies decide the order, not the order the model wrote them in.
    assert [a["key"] for a in roadmap["actions"]] == ["a1", "a2"]
    assert roadmap["totalWorkingDays"] == 8
    assert all(a["plannedStart"] is None for a in roadmap["actions"])


def test_roadmap_generation_is_idempotent_and_safe_under_concurrency(journey: Harness) -> None:
    journey.approve_sharing(finance="approved", transport="approved")
    with ThreadPoolExecutor(4) as pool:
        replies = list(pool.map(lambda _: journey.call("/roadmap"), range(4)))
    assert {r.status_code for r in replies} == {200}
    assert len({r.json()["roadmap"]["roadmapId"] for r in replies}) == 1
    assert journey.count(JourneyRoadmap) == 1 and journey.count(JourneyAction) == 2


def test_roadmap_approval_locks_the_exact_plan(journey: Harness) -> None:
    journey.approve_sharing(finance="approved", transport="approved")
    draft = journey.ok("/roadmap")["roadmap"]
    stale = {"roadmapId": draft["roadmapId"], "planHash": "0" * 64}
    assert _code(journey.call("/roadmap-approval", stale)) == "roadmap_changed"
    approved = journey.approve_roadmap()["roadmap"]
    assert approved["status"] == "approved" and approved["approvedAt"]
    assert approved["planHash"] == draft["planHash"]
    assert approved["sharingPlanVersion"] == 1
    assert [a["title"] for a in approved["actions"]] == [a["title"] for a in draft["actions"]]
    assert journey.approve_roadmap()["roadmap"]["actions"] == approved["actions"]


def test_roadmap_tampered_after_generation_is_refused(journey: Harness) -> None:
    journey.approve_sharing(finance="approved")
    draft = journey.ok("/roadmap")["roadmap"]

    async def tamper(session: Any) -> None:
        await session.execute(
            update(JourneyAction).values(department_id=journey.departments["academic"])
        )

    journey.db(tamper)
    body = {"roadmapId": draft["roadmapId"], "planHash": draft["planHash"]}
    assert _code(journey.call("/roadmap-approval", body)) == "roadmap_changed"


# --- Feature 04 ------------------------------------------------------------------------


def _ready(journey: Harness) -> dict[str, Any]:
    journey.approve_sharing(finance="approved", transport="approved")
    return journey.approve_roadmap()


def test_timeline_has_planned_dates_and_no_invented_progress(journey: Harness) -> None:
    roadmap = _ready(journey)["roadmap"]
    first, second = roadmap["actions"]
    assert first["plannedStart"] < first["plannedEnd"] < second["plannedStart"]
    assert second["plannedEnd"] < roadmap["outcomePlannedFor"]
    for action in roadmap["actions"]:
        assert action["status"] == "planned"
        assert action["actualStartedAt"] is action["actualCompletedAt"] is None
    assert roadmap["completedCount"] == 0


def test_passed_dates_never_complete_an_action(journey: Harness) -> None:
    _ready(journey)

    async def backdate(session: Any) -> None:
        past = datetime.now(UTC) - timedelta(days=60)
        await session.execute(
            update(JourneyAction).values(planned_start=past, planned_end=past + timedelta(days=1))
        )

    journey.db(backdate)
    roadmap = journey.state()["roadmap"]
    assert {a["status"] for a in roadmap["actions"]} == {"awaiting_update"}
    assert roadmap["completedCount"] == 0


def test_outcome_is_planned_grounded_and_cached(journey: Harness) -> None:
    _ready(journey)
    first = journey.ok("/outcome")["outcome"]
    assert first["phase"] == "planned" and first["verifiedResults"] == []
    assert {d["name"] for d in first["departments"]} == {"Financial Aid", "Transport Assistance"}
    assert journey.ok("/outcome")["outcome"]["outcomeId"] == first["outcomeId"]
    assert journey.engine.calls.count("student_outcome") == 1


@pytest.mark.parametrize(
    "claim",
    [
        "Your travel pass has been approved by the team.",
        "Transport support was provided last week.",
        "You will receive a scholarship from the school.",
        "The team guarantees you a place.",
        "You could get ₹500 each month.",
    ],
)
def test_outcome_with_unsupported_claims_is_refused(journey: Harness, claim: str) -> None:
    _ready(journey)
    journey.engine.replies["student_outcome"]["support_pathway"] = claim
    response = journey.call("/outcome")
    assert response.status_code == 502 and _code(response) == "engine_output_rejected"
    assert journey.count(JourneyOutcome) == 0


def test_only_recorded_department_updates_move_the_timeline(journey: Harness) -> None:
    transport = _ready(journey)["roadmap"]["actions"][1]
    journey.ok("/outcome")
    path = f"/actions/{transport['actionId']}/updates"
    note = "Options reviewed with the family; the application form was handed over."

    assert journey.call(path, {"status": "completed", "note": note}).status_code == 403
    finance = journey.call(path, {"status": "completed", "note": note}, FINANCE)
    assert _code(finance) == "action_not_found"
    blank = journey.call(path, {"status": "completed", "note": " " * 12}, TRANSPORT)
    assert blank.status_code == 422

    assert journey.call(path, {"status": "completed", "note": note}, TRANSPORT).status_code == 200
    state = journey.state()
    action = state["roadmap"]["actions"][1]
    assert action["status"] == "completed" and action["verifiedResult"] == note
    assert action["actualCompletedAt"] and action["plannedEnd"] == transport["plannedEnd"]
    assert state["outcome"] is None, "the earlier summary no longer describes the case"

    outcome = journey.ok("/outcome")["outcome"]
    assert outcome["phase"] == "in_progress"
    assert [r["result"] for r in outcome["verifiedResults"]] == [note]
    repeat = journey.call(path, {"status": "in_progress", "note": note}, TRANSPORT)
    assert _code(repeat) == "action_completed"


# --- Email -----------------------------------------------------------------------------


class FakeMail:
    def __init__(self, *results: bool) -> None:
        self.results, self.sent = list(results), []

    async def __call__(self, **message: Any) -> EmailDeliveryResult:
        self.sent.append(message)
        delivered = self.results.pop(0) if self.results else True
        return EmailDeliveryResult(
            delivered=delivered,
            provider_name="smtp",
            provider_status="test",
            message_id="m-1" if delivered else None,
            error_detail=None if delivered else "refused",
        )


def _with_mail(journey: Harness, monkeypatch: pytest.MonkeyPatch, mail: FakeMail) -> None:
    journey.settings = journey.settings.model_copy(
        update={"smtp_host": "smtp.test", "smtp_from_email": "support@school.test"}
    )
    monkeypatch.setattr(journey_workflow, "dispatch_email_via_provider", mail)


def test_email_goes_once_to_the_saved_address(
    journey: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    mail = FakeMail()
    _with_mail(journey, monkeypatch, mail)
    _ready(journey)
    state = journey.ok("/outcome/email")
    assert state["email"]["status"] == "sent" and state["email"]["sentAt"]
    assert state["maskedEmail"] == "a•••@example.com"
    journey.ok("/outcome/email")
    assert [m["to_address"] for m in mail.sent] == ["asha@example.com"]
    body = mail.sent[0]["body_text"]
    assert "Your support is planned" in body and "Financial Aid" in body
    assert "asha@example.com" not in json.dumps(state)


def test_double_click_sends_one_email(journey: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    mail = FakeMail()
    _with_mail(journey, monkeypatch, mail)
    _ready(journey)
    journey.ok("/outcome")
    with ThreadPoolExecutor(4) as pool:
        codes = {r.status_code for r in pool.map(lambda _: journey.call("/outcome/email"), "1234")}
    assert codes <= {200, 409}
    assert len(mail.sent) == 1 and journey.count(JourneyEmailDelivery) == 1


def test_failed_email_is_reported_and_can_be_retried(
    journey: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    mail = FakeMail(False, True)
    _with_mail(journey, monkeypatch, mail)
    _ready(journey)
    failed = journey.call("/outcome/email")
    assert failed.status_code == 502 and _code(failed) == "email_not_sent"
    assert journey.state()["email"]["status"] == "failed"
    assert journey.ok("/outcome/email")["email"]["status"] == "sent"
    assert journey.scalar(select(JourneyEmailDelivery.attempts)) == 2
    assert mail.sent[0]["idempotency_key"] == mail.sent[1]["idempotency_key"]


def test_missing_email_setup_is_explained_and_not_recorded_as_sent(journey: Harness) -> None:
    _ready(journey)
    response = journey.call("/outcome/email")
    assert response.status_code == 503 and _code(response) == "email_provider_unavailable"
    assert response.json()["error"]["details"] == {
        "missing_settings": ["SMTP_HOST", "SMTP_FROM_EMAIL"]
    }
    assert journey.count(JourneyEmailDelivery) == 0


def test_missing_student_email_then_coordinator_adds_it(
    journey: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    _with_mail(journey, monkeypatch, FakeMail())
    url = f"/api/v1/cases/{journey.case_id}/student-contact"
    assert journey.client.put(url, json={"email": ""}, headers=STUDENT).status_code == 403
    assert journey.client.put(url, json={"email": "nope"}, headers=COORDINATOR).status_code == 422
    cleared = journey.client.put(url, json={"email": ""}, headers=COORDINATOR)
    assert cleared.json() == {"maskedEmail": None, "linkedToStudent": True}
    _ready(journey)
    response = journey.call("/outcome/email")
    assert response.status_code == 409 and _code(response) == "student_email_missing"
    journey.client.put(url, json={"email": "new@example.com"}, headers=COORDINATOR)
    assert journey.ok("/outcome/email")["email"]["status"] == "sent"


# --- Security --------------------------------------------------------------------------


def test_student_cannot_open_or_change_another_students_case(journey: Harness) -> None:
    for path, method in (("", "GET"), ("/recommendations", "POST"), ("/outcome/email", "POST")):
        response = journey.call(path, headers=OTHER_STUDENT, method=method)
        assert response.status_code == 403 and _code(response) == "case_access_denied"
    assert journey.count(JourneySharingPlan) == 0


def test_production_ignores_development_identity_headers(journey: Harness) -> None:
    dev = {"X-Dev-Role": "student", "X-Dev-Actor-Id": "asha"}
    assert journey.call(headers=dev, method="GET").status_code == 401
    spoofed = {**OTHER_STUDENT, **dev}
    assert journey.call(headers=spoofed, method="GET").status_code == 403


def test_only_the_student_can_approve(journey: Harness) -> None:
    assert journey.state(COORDINATOR)["caseReady"] is True
    for path in ("/recommendations", "/restart", "/roadmap", "/outcome/email"):
        assert journey.call(path, headers=COORDINATOR).status_code == 403


def test_department_sees_only_its_own_approved_information(journey: Harness) -> None:
    journey.approve_sharing(finance="rejected", transport="approved")
    journey.approve_roadmap()
    view = journey.call("/department-view", headers=TRANSPORT, method="GET")
    assert view.status_code == 200
    assert [i["text"] for i in view.json()["items"]] == [FACTS["travel"]]
    assert len(view.json()["actions"]) == 1
    for name in ("family", "lessons", "grade"):
        assert FACTS[name] not in view.text

    assert journey.call("/department-view", headers=FINANCE, method="GET").status_code == 403
    # Claiming a department in a header is not proof of belonging to it.
    spoofed = {"Authorization": "Bearer tok-shared-officer", "X-Department-Code": "transport"}
    assert journey.call("/department-view", headers=spoofed, method="GET").status_code == 403


def test_earlier_records_survive_and_cannot_bypass_the_students_choice(journey: Harness) -> None:
    now = datetime.now(UTC)
    plan_id, support_id, task_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def legacy(session: Any) -> None:
        session.add(
            SharingPlan(
                id=plan_id,
                case_id=journey.case_id,
                plan_status="fully_authorized",
                policy_version="v1",
                created_by="c",
                approved_at=now,
            )
        )
        await session.flush()
        session.add(
            SharingPlanItem(
                sharing_plan_id=plan_id,
                department_id=journey.departments["finance"],
                authorization_status="authorized",
                requested_purpose="p",
                requested_categories=[],
                permitted_categories=[],
                filtered_payload={"secret": "old"},
                excluded_categories=[],
                blocked_reasons=[],
            )
        )
        session.add(
            SupportPlan(
                id=support_id,
                case_id=journey.case_id,
                sharing_plan_id=plan_id,
                plan_status="approved_for_feature_04",
                validation_status="passed",
                directory_freshness="now",
                created_by="c",
            )
        )
        await session.flush()
        session.add(
            SupportPlanTask(
                id=task_id,
                support_plan_id=support_id,
                department_id=journey.departments["finance"],
                role="primary",
                sequence_order=1,
                task_title="t",
                requirement_addressed="r",
                task_description="d",
                selection_rationale="s",
            )
        )
        await session.flush()
        session.add(
            DepartmentalHandoff(
                case_id=journey.case_id,
                support_plan_id=support_id,
                support_plan_task_id=task_id,
                department_id=journey.departments["finance"],
                status="verified",
                task_summary="old",
            )
        )

    journey.db(legacy)
    state = journey.state()
    assert state["hasEarlierRecords"] is True
    assert state["sharing"] is None and state["roadmap"] is None

    journey.approve_sharing(finance="rejected", transport="approved")
    journey.approve_roadmap()
    journey.ok("/restart")
    assert journey.count(DepartmentalHandoff) == 1 and journey.count(SupportPlan) == 1

    officer = {"Authorization": "Bearer tok-finance"}
    payload = f"/api/v1/sharing-plans/{plan_id}/departments/{journey.departments['finance']}"
    for url, headers in (
        (payload, officer),
        (f"/api/v1/cases/{journey.case_id}/follow-through", officer),
        (f"/api/v1/cases/{journey.case_id}/routing", COORDINATOR),
    ):
        response = journey.client.get(url, headers=headers)
        assert response.status_code == 409, url
        assert _code(response) == "case_uses_student_journey"


def test_case_still_in_review_cannot_start(journey: Harness) -> None:
    async def reopen(session: Any) -> None:
        await session.execute(update(Case).values(status="in_review"))

    journey.db(reopen)
    assert journey.state()["caseReady"] is False
    assert _code(journey.call("/recommendations")) == "case_not_ready"
