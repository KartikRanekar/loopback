"""Unit tests for journey scheduling, content rules, SMTP delivery and the migration."""

from __future__ import annotations

import asyncio
import smtplib
from datetime import UTC, datetime
from typing import Any

import pytest
from conftest import run_alembic

from app.core.config import Settings
from app.services import email_provider
from app.services.journey_engine import (
    ApprovedDepartment,
    ContentRejected,
    DepartmentInfo,
    OutcomeOut,
    RecommendationsOut,
    RoadmapOut,
    _strict_schema,
    check_claims,
    validate_roadmap,
)
from app.services.journey_schedule import ScheduleStep, build_schedule, total_working_days

# --- Scheduling ---


def _days(steps: list[ScheduleStep], approved_at: datetime) -> dict[str, tuple[str, str]]:
    return {
        s.key: (f"{s.start:%a %d %H:%M}", f"{s.end:%a %d %H:%M}")
        for s in build_schedule(steps, approved_at=approved_at, timezone="Asia/Kolkata")
    }


def test_schedule_follows_dependencies_and_skips_weekends() -> None:
    steps = [
        ScheduleStep("b", 2, ("a",)),
        ScheduleStep("a", 3),
        ScheduleStep("c", 1),
    ]
    # Tuesday 15 Dec 2026 in Kolkata. Work starts Wednesday; 09:00-17:00 IST is 03:30-11:30 UTC.
    approved = datetime(2026, 12, 15, 6, 0, tzinfo=UTC)
    assert _days(steps, approved) == {
        "a": ("Wed 16 03:30", "Fri 18 11:30"),
        "b": ("Mon 21 03:30", "Tue 22 11:30"),
        "c": ("Wed 16 03:30", "Wed 16 11:30"),
    }
    assert _days(steps, approved) == _days(steps, approved)
    assert total_working_days(steps) == 5


def test_schedule_uses_the_local_calendar_day() -> None:
    # 20:00 UTC on Thursday is already Friday in Kolkata, so work starts on Monday.
    late = datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
    assert _days([ScheduleStep("a", 1)], late)["a"][0] == "Mon 21 03:30"


@pytest.mark.parametrize(
    "steps",
    [
        [ScheduleStep("a", 1, ("b",)), ScheduleStep("b", 1, ("a",))],
        [ScheduleStep("a", 1, ("missing",))],
        [ScheduleStep("a", 1), ScheduleStep("a", 1)],
    ],
)
def test_impossible_schedules_are_rejected(steps: list[ScheduleStep]) -> None:
    with pytest.raises(ValueError):
        build_schedule(steps, approved_at=datetime.now(UTC), timezone="Asia/Kolkata")


# --- Content rules ---


@pytest.mark.parametrize(
    "text",
    [
        "The team can review your options and may suggest next steps.",
        "This does not guarantee a decision.",
        "You have approved the plan, so the teams can begin.",
        "Once your form has been approved, the team will contact you.",
        "The team will explain whether financial assistance is available.",
        "The team will provide information on scholarships and emergency funds.",
        "The team can give you guidance on financial support.",
        "Review your eligibility for a transport subsidy.",
        "Collect the documents you will give to the Financial Aid team.",
    ],
)
def test_honest_planned_language_is_accepted(text: str) -> None:
    check_claims(text, source="", work_completed=False)


@pytest.mark.parametrize(
    "text",
    [
        "The team will offer emergency funds.",
        "Arrange a transport subsidy for you.",
        "Transport subsidy approval letter",
        "This plan aims to secure financial support.",
    ],
)
def test_undecided_benefits_are_rejected(text: str) -> None:
    with pytest.raises(ContentRejected):
        check_claims(text, source="", work_completed=False)


def test_figures_must_come_from_the_case() -> None:
    check_claims("Travel costs ₹40 a day.", source="It costs 40 a day", work_completed=False)
    with pytest.raises(ContentRejected):
        check_claims("Support covers 50% of costs.", source="It costs 40", work_completed=False)


def _roadmap(description: str, **extra: Any) -> RoadmapOut:
    action = {
        "action_key": "a1",
        "department_code": "transport",
        "title": "Review travel options",
        "description": description,
        "why_needed": "The team needs to understand it.",
        "how_it_helps": "It may make travel easier for you.",
        "expected_outcome": "A clear list of options.",
        "deliverable": "A short list",
        "estimated_days": 2,
        "depends_on": [],
        **extra,
    }
    second = {**action, "action_key": "a2", "department_code": "finance", "depends_on": []}
    second["description"] = "Review the money worries described."
    return RoadmapOut(
        problem_statement="Travel is hard to manage.",
        expected_outcome="A plan that aims to help.",
        actions=[action, second],
    )


APPROVED = {
    "transport": ApprovedDepartment(
        DepartmentInfo("transport", "Transport", "d"), "p", "h", ["Travel is expensive"]
    ),
    "finance": ApprovedDepartment(
        DepartmentInfo("finance", "Finance", "d"),
        "p",
        "h",
        ["A parent lost their job during the summer holidays"],
    ),
}


def test_one_departments_action_cannot_quote_anothers_information() -> None:
    validate_roadmap(_roadmap("Review the travel options available."), APPROVED, "")
    with pytest.raises(ContentRejected, match="shared only with finance"):
        validate_roadmap(
            _roadmap("Help because a parent lost their job during the summer."), APPROVED, ""
        )


def test_roadmap_rejects_unapproved_missing_and_circular_work() -> None:
    plan = _roadmap("Review the travel options available.")
    with pytest.raises(ContentRejected, match="did not approve"):
        validate_roadmap(plan, {"transport": APPROVED["transport"]}, "")
    extra = {**APPROVED, "academic": APPROVED["finance"]}
    with pytest.raises(ContentRejected, match="Add an action"):
        validate_roadmap(plan, extra, "")
    with pytest.raises(ContentRejected, match="cycle"):
        validate_roadmap(_roadmap("Review the options.", depends_on=["a1"]), APPROVED, "")


@pytest.mark.parametrize("model", [RecommendationsOut, RoadmapOut, OutcomeOut])
def test_schemas_sent_to_the_provider_are_strict(model: Any) -> None:
    schema = _strict_schema(model, {"department_code": ["transport"]})

    def walk(node: dict[str, Any]) -> None:
        assert not {"$ref", "maxLength", "minimum", "pattern"} & set(node)
        if node["type"] == "object":
            assert node["additionalProperties"] is False
            assert node["required"] == list(node["properties"])
            for child in node["properties"].values():
                walk(child)
        if node["type"] == "array":
            walk(node["items"])

    walk(schema)


# --- SMTP ---


class FakeSMTP:
    log: list[Any] = []
    error: Exception | None = None

    def __init__(self, host: str, port: int, **_: Any) -> None:
        self.log.append((type(self).__name__, host, port))

    def __enter__(self) -> FakeSMTP:
        return self

    def __exit__(self, *_: Any) -> None:
        return None

    def starttls(self, context: Any) -> None:
        self.log.append("starttls")

    def login(self, username: str, password: str) -> None:
        self.log.append(("login", username))

    def send_message(self, message: Any) -> None:
        if self.error:
            raise self.error
        self.log.append(message)


class FakeSMTPSSL(FakeSMTP):
    pass


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSMTP]:
    FakeSMTP.log = FakeSMTPSSL.log = []
    FakeSMTP.error = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTPSSL)
    return FakeSMTP


def _send(**overrides: Any) -> email_provider.EmailDeliveryResult:
    settings = Settings(
        _env_file=None,
        **{
            "smtp_host": "smtp.test",
            "smtp_username": "user",
            "smtp_password": "s3cret",
            "smtp_from_email": "support@school.test",
            **overrides,
        },
    )
    return asyncio.run(
        email_provider.dispatch_email_via_provider(
            settings=settings,
            to_address="asha@example.com",
            subject="Summary",
            body_text="Hello • नमस्ते",
            idempotency_key="abc",
        )
    )


def test_smtp_sends_over_starttls_with_stable_message_id(smtp: type[FakeSMTP]) -> None:
    result = _send()
    assert result.delivered and result.message_id == "<abc@loopback.local>"
    connect, tls, login, message = smtp.log
    assert connect == ("FakeSMTP", "smtp.test", 587)
    assert (tls, login) == ("starttls", ("login", "user"))
    assert message["To"] == "asha@example.com" and message["From"] == "support@school.test"
    assert "नमस्ते" in message.get_content()


def test_port_465_uses_tls_from_the_start(smtp: type[FakeSMTP]) -> None:
    assert _send(smtp_port=465).delivered
    assert smtp.log[0][0] == "FakeSMTPSSL" and "starttls" not in smtp.log


def test_smtp_failure_is_not_success_and_hides_details(smtp: type[FakeSMTP]) -> None:
    smtp.error = smtplib.SMTPAuthenticationError(535, b"bad password s3cret")
    result = _send()
    assert not result.delivered
    assert result.error_detail and "s3cret" not in result.error_detail


def test_missing_smtp_settings_are_named(smtp: type[FakeSMTP]) -> None:
    result = _send(smtp_password=None)
    assert not result.delivered and "SMTP_PASSWORD" in (result.error_detail or "")
    assert smtp.log == []


# --- Migration ---


def test_journey_migration_is_reversible(postgres_url: str) -> None:
    run_alembic(postgres_url, "downgrade", "0006_feature_04_state_machine")
    run_alembic(postgres_url, "upgrade", "head")
