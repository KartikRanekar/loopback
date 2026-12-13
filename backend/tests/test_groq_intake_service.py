from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.services.groq_intake import GroqIntakeService


def _make_settings(**overrides: Any) -> Settings:
    defaults = {
        "llm_provider": "groq",
        "llm_api_key": "test-groq-key-not-real",
        "llm_model": "openai/gpt-oss-20b",
        "llm_timeout_seconds": 5.0,
        "llm_max_retries": 1,
        "intake_prompt_version": "intake-v1.0.0",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _mock_completion(content: str | None, refusal: str | None = None) -> Any:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content, refusal=refusal)
            )
        ]
    )


class _FakeCompletions:
    def __init__(self, outcomes: list[Any]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        next_item = self._outcomes.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return next_item


class _FakeAsyncGroq:
    def __init__(self, outcomes: list[Any]) -> None:
        self.completions = _FakeCompletions(outcomes)
        self.chat = SimpleNamespace(completions=self.completions)


@pytest.mark.asyncio
async def test_groq_service_valid_extraction_and_strict_schema() -> None:
    query = "I need an emergency housing grant because my lease ends on June 1, 2026."
    valid_json = json.dumps(
        {
            "is_support_related": True,
            "input_clarity": "clear",
            "problem_summary": (
                "Student requests an emergency housing grant before lease end on June 1, 2026."
            ),
            "support_requirements": [
                {
                    "requirement": "Emergency housing grant assistance",
                    "evidence_quote": "need an emergency housing grant",
                }
            ],
            "confirmed_facts": [
                {
                    "fact": "Current lease ends on June 1, 2026",
                    "evidence_quote": "lease ends on June 1, 2026",
                }
            ],
            "relevant_deadlines": [
                {
                    "original_deadline_wording": "June 1, 2026",
                    "normalized_date": "2026-06-01",
                    "evidence_quote": "lease ends on June 1, 2026",
                }
            ],
            "missing_information": [],
        }
    )
    fake_client = _FakeAsyncGroq([_mock_completion(valid_json)])
    service = GroqIntakeService(settings=_make_settings(), client=fake_client)  # type: ignore[arg-type]

    outcome = await service.extract_and_validate(query)
    assert outcome.model_provider == "groq"
    assert outcome.model_name == "openai/gpt-oss-20b"
    assert outcome.attempts_used == 1
    assert fake_client.completions.calls[0]["response_format"]["type"] == "json_schema"
    assert (
        fake_client.completions.calls[0]["response_format"]["json_schema"]["strict"]
        is True
    )


@pytest.mark.asyncio
async def test_groq_service_performs_single_corrective_retry_and_fails_on_second_invalid() -> None:
    query = "I missed my financial aid verification upload."
    bad_payload = json.dumps(
        {
            "is_support_related": True,
            "input_clarity": "partially_clear",
            "problem_summary": "Student missed financial aid verification upload.",
            "support_requirements": [],
            "confirmed_facts": [
                {
                    "fact": "Student lives off campus",
                    "evidence_quote": "lives off campus",
                }
            ],
            "relevant_deadlines": [],
            "missing_information": [],
        }
    )
    fake_client = _FakeAsyncGroq(
        [_mock_completion(bad_payload), _mock_completion(bad_payload)]
    )
    service = GroqIntakeService(settings=_make_settings(), client=fake_client)  # type: ignore[arg-type]

    with pytest.raises(AppError) as exc_info:
        await service.extract_and_validate(query)

    assert exc_info.value.code == "evidence_validation_failed"
    assert exc_info.value.status_code == 422
    assert len(fake_client.completions.calls) == 2


@pytest.mark.asyncio
async def test_groq_service_handles_invalid_json_from_model() -> None:
    fake_client = _FakeAsyncGroq([_mock_completion("{not valid json")])
    service = GroqIntakeService(settings=_make_settings(), client=fake_client)  # type: ignore[arg-type]

    with pytest.raises(AppError) as exc_info:
        await service.extract_and_validate("I need help registering for fall classes.")

    assert exc_info.value.code == "llm_extraction_failed"


@pytest.mark.asyncio
async def test_groq_service_retries_timeout_and_raises_llm_unavailable() -> None:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    timeout_err = groq.APITimeoutError(request=req)
    fake_client = _FakeAsyncGroq([timeout_err, timeout_err])
    service = GroqIntakeService(
        settings=_make_settings(llm_max_retries=1),
        client=fake_client,  # type: ignore[arg-type]
    )

    with pytest.raises(AppError) as exc_info:
        await service.extract_and_validate("I need help with my tuition balance.")

    assert exc_info.value.code == "llm_unavailable"
    assert exc_info.value.status_code == 503
    assert len(fake_client.completions.calls) == 2


@pytest.mark.asyncio
async def test_groq_service_handles_not_found_distinctly_and_redacts_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(status_code=404, request=req)
    not_found_err = groq.NotFoundError(
        message="Model missing with key gsk_secret_1234567890",
        response=resp,
        body={"error": {"message": "Unknown path or model"}},
    )
    fake_client = _FakeAsyncGroq([not_found_err])
    service = GroqIntakeService(settings=_make_settings(), client=fake_client)  # type: ignore[arg-type]

    with caplog.at_level(logging.WARNING):
        with pytest.raises(AppError) as exc_info:
            await service.extract_and_validate("I need help with my tuition balance.")

    assert exc_info.value.code == "llm_model_unavailable"
    assert exc_info.value.status_code == 502
    assert "gsk_secret_1234567890" not in exc_info.value.message
    assert "gsk_secret_1234567890" not in caplog.text
    assert "model_or_endpoint_not_found" in caplog.text
    assert "openai/gpt-oss-20b" in caplog.text
