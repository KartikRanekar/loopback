from __future__ import annotations

import asyncio
import smtplib
import ssl
import uuid
from dataclasses import dataclass
from email.message import EmailMessage

import httpx

from app.core.config import Settings


@dataclass(frozen=True)
class EmailDeliveryResult:
    delivered: bool
    provider_name: str
    provider_status: str
    message_id: str | None = None
    error_detail: str | None = None


def resolve_email_provider(settings: Settings) -> str:
    """EMAIL_PROVIDER wins; otherwise a configured SMTP_HOST selects SMTP."""
    provider = (settings.email_provider or "").strip().lower()
    if not provider and (settings.smtp_host or "").strip():
        return "smtp"
    return provider


def missing_email_settings(settings: Settings) -> list[str]:
    """Names (never values) of the settings still needed before email can be sent."""
    provider = resolve_email_provider(settings)
    if provider == "resend":
        required = {"EMAIL_API_KEY": settings.email_api_key, "EMAIL_FROM": settings.email_from}
    else:
        required = {
            "SMTP_HOST": settings.smtp_host,
            "SMTP_FROM_EMAIL": settings.smtp_from_email or settings.email_from,
        }
        if (settings.smtp_username or "").strip():
            required["SMTP_PASSWORD"] = settings.smtp_password
    return [name for name, value in required.items() if not (value or "").strip()]


def check_email_provider_configuration(settings: Settings) -> tuple[bool, str | None]:
    """Return whether a real email provider is configured without leaking secrets."""
    provider = resolve_email_provider(settings)
    if provider not in {"", "resend", "smtp"}:
        return (
            False,
            f"Unsupported EMAIL_PROVIDER '{provider}'. Use 'smtp' or 'resend'.",
        )
    missing = missing_email_settings(settings)
    if missing:
        return False, f"Email provider is not configured (missing {', '.join(missing)})."
    return True, None


def _send_smtp(
    settings: Settings,
    *,
    to_address: str,
    subject: str,
    body_text: str,
    message_id: str,
) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from_email or settings.email_from
    message["To"] = to_address
    message["Subject"] = subject
    message["Message-ID"] = message_id
    message.set_content(body_text)

    context = ssl.create_default_context()
    host = (settings.smtp_host or "").strip()
    # Port 465 is TLS from the first byte; other ports upgrade with STARTTLS.
    implicit_tls = settings.smtp_use_tls and settings.smtp_port == 465
    connection = (
        smtplib.SMTP_SSL(host, settings.smtp_port, timeout=20, context=context)
        if implicit_tls
        else smtplib.SMTP(host, settings.smtp_port, timeout=20)
    )
    with connection as client:
        if settings.smtp_use_tls and not implicit_tls:
            client.starttls(context=context)
        if (settings.smtp_username or "").strip():
            client.login(settings.smtp_username, settings.smtp_password or "")
        client.send_message(message)


async def dispatch_email_via_provider(
    *,
    settings: Settings,
    to_address: str,
    subject: str,
    body_text: str,
    idempotency_key: str | None = None,
) -> EmailDeliveryResult:
    """Dispatch an email via the configured external provider. Never simulates delivery."""
    configured, reason = check_email_provider_configuration(settings)
    provider = resolve_email_provider(settings) or "unconfigured"
    if not configured:
        return EmailDeliveryResult(
            delivered=False,
            provider_name=provider,
            provider_status="Unconfigured",
            error_detail=reason,
        )

    if not to_address.strip() or "@" not in to_address:
        return EmailDeliveryResult(
            delivered=False,
            provider_name=provider,
            provider_status="Invalid recipient",
            error_detail="A valid recipient email address is required.",
        )

    if provider == "smtp":
        message_id = f"<{idempotency_key or uuid.uuid4()}@loopback.local>"
        try:
            await asyncio.to_thread(
                _send_smtp,
                settings,
                to_address=to_address.strip(),
                subject=subject,
                body_text=body_text,
                message_id=message_id,
            )
        except (smtplib.SMTPException, OSError, ValueError) as exc:
            # SMTP error text can echo addresses or credentials, so keep only its type.
            return EmailDeliveryResult(
                delivered=False,
                provider_name="smtp",
                provider_status="SMTP delivery failed",
                error_detail=f"SMTP server did not accept the message ({type(exc).__name__}).",
            )
        return EmailDeliveryResult(
            delivered=True,
            provider_name="smtp",
            provider_status="Accepted by SMTP server",
            message_id=message_id,
        )

    if provider == "resend":
        headers = {
            "Authorization": f"Bearer {settings.email_api_key}",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers=headers,
                    json={
                        "from": settings.email_from,
                        "to": [to_address.strip()],
                        "subject": subject,
                        "text": body_text,
                    },
                )
        except httpx.HTTPError as exc:
            return EmailDeliveryResult(
                delivered=False,
                provider_name="resend",
                provider_status="Provider connection error",
                error_detail=f"Email provider request failed ({type(exc).__name__}).",
            )

        if resp.status_code in {200, 201, 202}:
            data = resp.json()
            return EmailDeliveryResult(
                delivered=True,
                provider_name="resend",
                provider_status="Accepted by Resend",
                message_id=str(data.get("id") or ""),
            )

        return EmailDeliveryResult(
            delivered=False,
            provider_name="resend",
            provider_status=f"Provider rejected ({resp.status_code})",
            error_detail=f"Email provider returned HTTP {resp.status_code}.",
        )

    return EmailDeliveryResult(
        delivered=False,
        provider_name=provider,
        provider_status="Unsupported provider",
        error_detail=f"Unsupported EMAIL_PROVIDER '{provider}'.",
    )
