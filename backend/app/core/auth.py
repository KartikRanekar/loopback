from __future__ import annotations

import hmac
from dataclasses import dataclass

from fastapi import Depends, Header, status

from app.core.config import Settings, get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class CoordinatorIdentity:
    """Trusted coordinator identity derived strictly from server-side auth context."""

    actor_id: str
    actor_type: str
    is_authenticated: bool
    auth_mode: str


async def get_current_coordinator(
    authorization: str | None = Header(default=None),
    x_dev_coordinator_id: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> CoordinatorIdentity:
    """Resolve the acting coordinator identity from a trusted server auth boundary.

    Production behavior:
    - Requires a valid Bearer token matching `COORDINATOR_BEARER_TOKEN` (until full
      institution SSO/JWT verification is integrated).
    - Never reads `approved_by` from the HTTP request body.

    Development-only opt-in mode:
    - Enabled ONLY when `APP_ENV == "development"` AND `ALLOW_DEV_COORDINATOR_AUTH=true`.
    - Explicitly disabled in all non-development environments.
    - Recorded clearly as unauthenticated development activity (`dev_unauthenticated`).
    """
    configured_token = (settings.coordinator_bearer_token or "").strip()

    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            if configured_token and hmac.compare_digest(token.strip(), configured_token):
                return CoordinatorIdentity(
                    actor_id="coordinator:bearer-token",
                    actor_type="coordinator",
                    is_authenticated=True,
                    auth_mode="bearer_token",
                )
            raise AppError(
                code="coordinator_auth_required",
                message="Invalid coordinator authentication credentials.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    if settings.is_development and settings.allow_dev_coordinator_auth:
        dev_label = (x_dev_coordinator_id or "").strip()
        actor_id = (
            f"dev-unauthenticated:{dev_label[:64]}"
            if dev_label
            else "dev-unauthenticated:local-coordinator"
        )
        return CoordinatorIdentity(
            actor_id=actor_id,
            actor_type="dev_unauthenticated",
            is_authenticated=False,
            auth_mode="development_opt_in",
        )

    raise AppError(
        code="coordinator_auth_required",
        message=(
            "Coordinator authentication is required for this action. "
            "Provide a valid Bearer token."
        ),
        status_code=status.HTTP_401_UNAUTHORIZED,
    )
