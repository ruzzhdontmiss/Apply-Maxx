from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    app_url: str = "http://localhost:5173"
    database_url: str = "sqlite:///./apply_maxx.db"
    auth_secret: str = "development-only-change-me"
    session_https_only: bool = False
    session_same_site: str | None = None
    csrf_enforce_all: bool = False

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def effective_https_only(self) -> bool:
        return True if self.is_production else self.session_https_only

    @property
    def effective_same_site(self) -> str:
        if self.session_same_site in {"lax", "strict", "none"}:
            return self.session_same_site
        return "none" if self.effective_https_only else "lax"

    @property
    def normalized_app_url(self) -> str:
        return self.app_url.rstrip("/")
    rate_limit_enabled: bool = True
    rate_limit_auth_per_min: int = 30
    rate_limit_api_per_min: int = 120
    redis_url: str | None = None
    temporal_address: str | None = None
    temporal_namespace: str = "default"
    temporal_task_queue: str = "apply-maxx-orchestration"
    storage_endpoint: str | None = None
    storage_bucket: str = "apply-maxx-private"
    storage_access_key: str | None = None
    storage_secret_key: str | None = None
    storage_region: str = "us-east-1"

    # LLM configuration (Gemini default; Groq, DeepSeek, OpenAI, Anthropic supported)
    ai_provider: str = "gemini"
    ai_model: str = "gemini-flash-lite-latest"
    ai_fallback_provider: str | None = "groq"
    ai_api_key: str | None = None
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    ai_timeout_seconds: float = 20.0
    ai_max_retries: int = 2
    ai_max_output_tokens: int = 1200

    # Per-task routing overrides (optional: "<provider>:<model>")
    ai_route_extraction: str | None = None
    ai_route_drafting: str | None = None
    ai_route_reasoning: str | None = None

    # Cost budget limits (USD; <= 0 disables cap)
    ai_daily_budget_usd: float = 1.0
    ai_monthly_budget_usd: float = 15.0

    # Official aggregator API credentials
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    adzuna_country: str = "in"
    adzuna_max_pages: int = 2
    jooble_api_key: str | None = None
    jooble_base_url: str = "https://in.jooble.org"
    jooble_location: str = "India"
    jooble_max_pages: int = 2
    usajobs_api_key: str | None = None
    usajobs_user_agent: str | None = None

    # External action safety defaults
    live_application_submission: bool = False
    live_email_sending: bool = False
    application_daily_cap: int = 0
    email_daily_cap: int = 0


@lru_cache
def settings() -> Settings:
    return Settings()
