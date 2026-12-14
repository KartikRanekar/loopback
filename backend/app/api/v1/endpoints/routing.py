from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.routing import (
    RoutingPlanApproveRequest,
    RoutingPlanDraftUpdateRequest,
    RoutingWorkspaceResponse,
)
from app.services.routing_workflow import (
    approve_routing_plan,
    generate_and_persist_routing_plan,
    get_routing_workspace,
    save_routing_plan_draft,
)

router = APIRouter(tags=["routing-support-plan"])


@router.get(
    "/cases/{case_id}/routing",
    response_model=RoutingWorkspaceResponse,
    summary="Evaluate and retrieve Feature 03 routing recommendations and support plan",
)
async def get_case_routing(
    case_id: uuid.UUID,
    _: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RoutingWorkspaceResponse:
    return await get_routing_workspace(
        session=session,
        case_id=case_id,
        settings=settings,
    )


@router.post(
    "/cases/{case_id}/routing/generate",
    response_model=RoutingWorkspaceResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate and persist an idempotent Feature 03 support plan",
)
async def post_generate_routing_plan(
    case_id: uuid.UUID,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RoutingWorkspaceResponse:
    return await generate_and_persist_routing_plan(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
    )


@router.patch(
    "/cases/{case_id}/routing/plan",
    response_model=RoutingWorkspaceResponse,
    summary="Save coordinator edits to Feature 03 support plan tasks",
)
async def patch_routing_plan_draft(
    case_id: uuid.UUID,
    payload: RoutingPlanDraftUpdateRequest,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RoutingWorkspaceResponse:
    return await save_routing_plan_draft(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        payload=payload,
    )


@router.post(
    "/cases/{case_id}/routing/approve",
    response_model=RoutingWorkspaceResponse,
    summary="Explicit coordinator approval of the Feature 03 support plan",
)
async def post_approve_routing_plan(
    case_id: uuid.UUID,
    payload: RoutingPlanApproveRequest | None = None,
    actor: AuthenticatedActor = Depends(require_roles("coordinator", "administrator")),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> RoutingWorkspaceResponse:
    return await approve_routing_plan(
        session=session,
        case_id=case_id,
        actor=actor,
        settings=settings,
        approval_note=payload.approval_note if payload else None,
    )
