from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or the repo-root .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", str(_REPO_ROOT_ENV)),
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_ignore_empty=True,
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "LOOPBACK API"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000"

    database_url: str | None = None
    db_ssl_mode: str = "require"
    db_statement_cache_size: int | None = None

    llm_provider: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2

    intake_max_query_length: int = 5000
    intake_prompt_version: str = "intake-v1.0.0"
    consent_policy_version: str = "consent-policy-v1.0.0"

    # Authentication & RBAC boundary:
    # - In production, set role-specific Bearer tokens (or plug in SSO/JWT verification).
    # - Development bypass requires BOTH APP_ENV=development AND ALLOW_DEV_COORDINATOR_AUTH=true.
    coordinator_bearer_token: str | None = None
    student_bearer_token: str | None = None
    department_officer_bearer_token: str | None = None
    administrator_bearer_token: str | None = None
    # JSON object of per-student tokens, e.g. {"student-42": "<long random token>"}.
    # Each student can open only the cases linked to their own student id.
    student_access_tokens: dict[str, str] = {}
    # JSON object of per-department tokens, e.g. {"financial_aid": "<long random token>"}.
    # The department comes from the token, so officers cannot claim another department.
    department_access_tokens: dict[str, str] = {}
    allow_dev_coordinator_auth: bool = False

    chroma_mode: str = "local"
    chroma_persist_dir: str = ".data/chroma"
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    chroma_ssl: bool = False
    chroma_api_key: str | None = None
    chroma_tenant: str | None = None
    chroma_database: str | None = None
    chroma_collection: str = "loopback_department_policies"

    email_provider: str | None = None
    email_api_key: str | None = None
    email_from: str | None = None

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True

    # Student journey (Features 02-04)
    journey_prompt_version: str = "journey-v1.0.0"
    app_timezone: str = "Asia/Kolkata"

    max_upload_mb: int = 15

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_development(self) -> bool:
        return self.app_env.strip().lower() == "development"


def normalize_groq_base_url(raw_base_url: str | None) -> str | None:
    """Normalize LLM_BASE_URL for AsyncGroq.

    The official `groq` Python SDK appends `/openai/v1/...` automatically to `base_url`.
    If `LLM_BASE_URL` is configured with a trailing `/openai/v1` (common in generic
    OpenAI-compatible setups), strip that redundant suffix to prevent double paths
    like `/openai/v1/openai/v1/chat/completions` (which causes 404 NotFoundError).
    """
    cleaned = (raw_base_url or "").strip().rstrip("/")
    if not cleaned:
        return None
    if cleaned.lower().endswith("/openai/v1"):
        cleaned = cleaned[: -len("/openai/v1")].rstrip("/")
    return cleaned or None


def validate_groq_configuration(settings: Settings) -> tuple[str, str]:
    """Validate LLM settings for Groq without exposing credentials.

    Returns (model_name, api_key).
    """
    provider = (settings.llm_provider or "").strip().lower()
    if provider != "groq":
        raise ValueError(
            "LLM_PROVIDER must be configured as 'groq' for Feature 01 intake extraction."
        )

    api_key = (settings.llm_api_key or "").strip()
    if not api_key:
        raise ValueError("LLM_API_KEY is not configured for the Groq provider.")

    model = (settings.llm_model or "").strip()
    if not model:
        raise ValueError("LLM_MODEL must be configured for the Groq provider.")

    return model, api_key


def validate_database_configuration(settings: Settings) -> str:
    """Validate that DATABASE_URL is configured without leaking the DSN."""
    database_url = (settings.database_url or "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL is not configured.")
    return database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
