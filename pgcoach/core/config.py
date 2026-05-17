from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Single source of truth.

    Read from environment variables (and `.env` in dev). Every service
    (api, worker, workload) constructs one of these at startup.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ---- LLM ----
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="PGCOACH_LLM_MODEL")
    llm_temperature: float = Field(default=0.0, alias="PGCOACH_LLM_TEMPERATURE")

    # ---- Target DB ----
    target_db_host: str = Field(alias="TARGET_DB_HOST")
    target_db_port: int = Field(default=5432, alias="TARGET_DB_PORT")
    target_db_name: str = Field(alias="TARGET_DB_NAME")
    target_db_user: str = Field(alias="TARGET_DB_USER")
    target_db_password: str = Field(alias="TARGET_DB_PASSWORD")

    # ---- Coach DB ----
    coach_db_host: str = Field(alias="COACH_DB_HOST")
    coach_db_port: int = Field(default=5432, alias="COACH_DB_PORT")
    coach_db_name: str = Field(alias="COACH_DB_NAME")
    coach_db_user: str = Field(alias="COACH_DB_USER")
    coach_db_password: str = Field(alias="COACH_DB_PASSWORD")

    # ---- Redis ----
    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")

    # ---- API ----
    api_token: str = Field(default="dev-token-change-me", alias="PGCOACH_API_TOKEN")
    cors_origins: str = Field(
        default="http://localhost:3000", alias="PGCOACH_API_CORS_ORIGINS"
    )

    # ---- Worker ----
    poll_interval_seconds: int = Field(default=30, alias="PGCOACH_POLL_INTERVAL_SECONDS")
    top_k_queries: int = Field(default=20, alias="PGCOACH_TOP_K_QUERIES")
    min_mean_exec_ms: float = Field(default=5.0, alias="PGCOACH_MIN_MEAN_EXEC_MS")
    agent_enabled: bool = Field(default=True, alias="PGCOACH_AGENT_ENABLED")

    # ---- Workload ----
    workload_rps: float = Field(default=5.0, alias="PGCOACH_WORKLOAD_RPS")

    @property
    def coach_dsn_async(self) -> str:
        return (
            f"postgresql+asyncpg://{self.coach_db_user}:{self.coach_db_password}"
            f"@{self.coach_db_host}:{self.coach_db_port}/{self.coach_db_name}"
        )

    @property
    def coach_dsn_sync(self) -> str:
        return (
            f"postgresql+psycopg://{self.coach_db_user}:{self.coach_db_password}"
            f"@{self.coach_db_host}:{self.coach_db_port}/{self.coach_db_name}"
        )

    @property
    def target_dsn_async(self) -> str:
        return (
            f"postgresql+asyncpg://{self.target_db_user}:{self.target_db_password}"
            f"@{self.target_db_host}:{self.target_db_port}/{self.target_db_name}"
        )

    @property
    def target_dsn_raw(self) -> str:
        return (
            f"postgresql://{self.target_db_user}:{self.target_db_password}"
            f"@{self.target_db_host}:{self.target_db_port}/{self.target_db_name}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
