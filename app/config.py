"""Runtime settings, read from environment variables (12-factor)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ONBOARD_", extra="ignore")

    database_url: str | None = None          # None: in-memory store (tests, local demo)
    model_provider: str = "offline"          # "offline" or "bedrock"
    bedrock_model_id: str = "anthropic.claude-3-5-haiku-20241022-v1:0"
    aws_region: str = "us-east-1"
    knowledge_base_id: str | None = None     # Bedrock Knowledge Base id; None: handbook search in the store
    guardrail_id: str | None = None          # Bedrock Guardrail id; None: no guardrail call


@lru_cache
def get_settings() -> Settings:
    return Settings()
