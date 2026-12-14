from __future__ import annotations

import hmac
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Depends, Header, status

from app.core.config import Settings, get_settings
from app.core.errors import AppError

ActorRole = Literal["student", "coordinator", "department_officer", "administrator"]


@dataclass(frozen=True)
class AuthenticatedActor:
    """Trusted server-resolved actor identity and RBAC role."""

    actor_id: str
    actor_type: str
    role: ActorRole
    department_code: str | None
    is_authenticated: bool
    auth_mode: str
    # True only when the credential itself proves the department (not a request header).
    department_verified: bool = False


# Preserved alias for Feature 01 compatibility
CoordinatorIdentity = AuthenticatedActor


def _resolve_token_actor(
    token: str,
    settings: Settings,
    department_code_header: str | None,
) -> AuthenticatedActor | None:
    role_tokens: list[tuple[ActorRole, str | None]] = [
        ("student", settings.student_bearer_token),
        ("coordinator", settings.coordinator_bearer_token),
        ("department_officer", settings.department_officer_bearer_token),
        ("administrator", settings.administrator_bearer_token),
    ]
    for role, configured in role_tokens:
        expected = (configured or "").strip()
        if expected and hmac.compare_digest(token, expected):
            dept_code = (
                (department_code_header or "").strip().lower() or None
                if role == "department_officer"
                else None
            )
            return AuthenticatedActor(
                actor_id=f"{role}:bearer-token",
                actor_type=role,
                role=role,
                department_code=dept_code,
                is_authenticated=True,
                auth_mode="bearer_token",
            )
    for code, expected in settings.department_access_tokens.items():
        if expected.strip() and hmac.compare_digest(token, expected.strip()):
            return AuthenticatedActor(
                actor_id=f"department_officer:{code.strip().lower()}",
                actor_type="department_officer",
                role="department_officer",
                department_code=code.strip().lower(),
                is_authenticated=True,
                auth_mode="bearer_token",
                department_verified=True,
            )
    for student_id, expected in settings.student_access_tokens.items():
        if expected.strip() and hmac.compare_digest(token, expected.strip()):
            return AuthenticatedActor(
                actor_id=f"student:{student_id}",
                actor_type="student",
                role="student",
                department_code=None,
                is_authenticated=True,
                auth_mode="bearer_token",
            )
    return None


async def get_authenticated_actor(
    authorization: str | None = Header(default=None),
    x_dev_coordinator_id: str | None = Header(default=None),
    x_dev_role: str | None = Header(default=None),
    x_dev_actor_id: str | None = Header(default=None),
    x_dev_department_code: str | None = Header(default=None),
    x_department_code: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedActor:
    """Resolve actor identity from trusted server-side auth context.

    Production behavior:
    - Validates Bearer token against server-configured credentials.
    - Never trusts unauthenticated role or actor headers.

    Development-only opt-in mode:
    - Active ONLY when APP_ENV == "development" AND ALLOW_DEV_COORDINATOR_AUTH == true.
    - Clearly marked as `is_authenticated=False` and `auth_mode="development_opt_in"`.
    """
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            actor = _resolve_token_actor(
                token.strip(),
                settings,
                x_department_code or x_dev_department_code,
            )
            if actor is not None:
                return actor
            raise AppError(
                code="coordinator_auth_required",
                message="Invalid authentication credentials.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    if settings.is_development and settings.allow_dev_coordinator_auth:
        raw_role = (x_dev_role or "coordinator").strip().lower()
        if raw_role not in {"student", "coordinator", "department_officer", "administrator"}:
            raise AppError(
                code="insufficient_permissions",
                message="Unsupported development role specified.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        role: ActorRole = raw_role  # type: ignore[assignment]
        raw_actor = (x_dev_actor_id or x_dev_coordinator_id or "").strip()
        actor_label = raw_actor[:64] if raw_actor else f"local-{role}"
        dept_code = (
            (x_dev_department_code or x_department_code or "").strip().lower() or None
            if role == "department_officer"
            else None
        )
        return AuthenticatedActor(
            actor_id=f"dev-unauthenticated:{actor_label}",
            actor_type="dev_unauthenticated",
            role=role,
            department_code=dept_code,
            is_authenticated=False,
            auth_mode="development_opt_in",
            department_verified=dept_code is not None,
        )

    raise AppError(
        code="coordinator_auth_required",
        message="Authentication is required for this action. Provide a valid Bearer token.",
        status_code=status.HTTP_401_UNAUTHORIZED,
    )


def require_roles(
    *allowed_roles: ActorRole,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedActor]]:
    """FastAPI dependency enforcing least-privilege RBAC role access."""

    async def _dependency(
        actor: AuthenticatedActor = Depends(get_authenticated_actor),
    ) -> AuthenticatedActor:
        if actor.role not in allowed_roles:
            raise AppError(
                code="insufficient_permissions",
                message=(
                    f"Role '{actor.role}' is not authorized for this operation. "
                    f"Required role: {', '.join(allowed_roles)}."
                ),
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if actor.role == "department_officer" and not actor.department_code:
            raise AppError(
                code="department_access_denied",
                message="Department officer identity must specify an authorized department code.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return actor

    return _dependency


async def get_current_coordinator(
    actor: AuthenticatedActor = Depends(require_roles("coordinator")),
) -> CoordinatorIdentity:
    """Preserved Feature 01 coordinator auth dependency."""
    return actor
