from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Human-supervised student support case orchestration API.",
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Request-ID",
        "Idempotency-Key",
        "X-Dev-Coordinator-Id",
        "X-Dev-Role",
        "X-Dev-Actor-Id",
        "X-Dev-Department-Code",
        "X-Department-Code",
    ],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["system"], include_in_schema=False)
async def root() -> dict[str, str]:
    return {
        "service": "LOOPBACK API",
        "docs": "/docs",
        "health": f"{settings.api_v1_prefix}/health",
    }
