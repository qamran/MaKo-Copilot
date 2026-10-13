"""Settings loaded from the environment and `.env`. The API key is the only secret."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openrouter_api_key: SecretStr
    helper_model: str = "openai/gpt-6-luna"
    answer_model: str = "openai/gpt-6-luna"
    decision_model: str = "typesafe/jev-1.13"
    embedding_model: str = "intfloat/multilingual-e5-base"
    raw_dir: Path = Path("data/raw")
    vectorstore_dir: Path = Path("data/vectorstore")
    retrieval_k: int = 6
    # Calibrated 2026-10-13 (dev-plan Decisions): e5 cosine is compressed (relevant 0.84-0.89, off-topic 0.75-0.83),
    # so it is only a noise floor; Jev grading is the relevance filter (unrelated ~0, on-topic >= 1).
    retrieval_min_score: float = 0.75
    retrieval_min_grade: float = 0.9  # Jev rubric index 0-3

    @field_validator("openrouter_api_key")
    @classmethod
    def _key_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("OPENROUTER_API_KEY is empty; set it in .env")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
