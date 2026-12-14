from fastapi import APIRouter, Depends

from app.api.v1.endpoints import consent, follow_through, health, intake, journey, routing
from app.api.v1.endpoints.journey import block_superseded_workflow

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(intake.router)
api_router.include_router(journey.router)

# Earlier staff-operated workflow. Kept for directory, policy and document administration and
# for cases that never entered the student journey; the student screens do not use it.
for staff_router in (consent.router, routing.router, follow_through.router):
    api_router.include_router(staff_router, dependencies=[Depends(block_superseded_workflow)])
