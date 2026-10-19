"""Settings loaded from the environment and `.env`. The API key is the only secret."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    openrouter_api_key: SecretStr
    helper_model: str = "openai/gpt-6-luna"
    answer_model: str = "openai/gpt-6-luna"
    # Tried automatically when the answer model is blocked or withdrawn (#55, Sprint 1 review): another provider
    # family than the default, priced in src/observability.py (≈ $0.009 per ID-check question, Decisions › Model switcher).
    answer_fallback_model: str = "anthropic/claude-haiku-4.5"
    decision_model: str = "typesafe/jev-1.13"
    # Qwen3 via OpenRouter, pinned to zero-retention providers (6.7, D0/D1 revised 2026-10-16); set
    # "intfloat/multilingual-e5-base" to embed locally instead (needs a re-ingest; the fingerprint triggers it).
    embedding_model: str = "qwen/qwen3-embedding-8b"
    raw_dir: Path = PROJECT_ROOT / "data" / "raw"
    vectorstore_dir: Path = PROJECT_ROOT / "data" / "vectorstore"
    log_dir: Path = PROJECT_ROOT / "logs"
    retrieval_k: int = 6
    # Noise floor for the vector side; Jev grading is the relevance filter (unrelated ~0, on-topic >= 1).
    # Qwen3 8B, calibrated 2026-10-16 (dev-plan Decisions): top-1 cosine of the 15 golden questions 0.64-0.83,
    # off-topic 0.31-0.49. e5 (2026-10-13) was compressed and overlapping (0.84-0.89 vs 0.75-0.83) and used 0.75.
    retrieval_min_score: float = 0.5
    retrieval_min_grade: float = 0.9  # Jev rubric index 0-3
    # Input guard (Jev), calibrated 2026-10-14 on tests/security_prompts.py (dev-plan Decisions):
    # injection: legitimate <= 0.07, attacks >= 0.91; off_topic: legitimate <= 0.37 (a follow-up), off-topic 1.00.
    guard_injection_threshold: float = 0.5
    guard_off_topic_threshold: float = 0.7

    @field_validator("openrouter_api_key")
    @classmethod
    def _key_not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("OPENROUTER_API_KEY is empty; set it in .env")
        return value


# Answer models selectable in the sidebar (dev-plan D2): the course key allows these on OpenRouter. Each needs a price
# in src/observability.py. The helper model and Jev stay fixed: their prompts and thresholds were tuned for them.
ANSWER_MODELS: tuple[str, ...] = ("openai/gpt-6-luna", "anthropic/claude-haiku-4.5", "anthropic/claude-sonnet-5.5")


def answer_model_choices(settings: Settings) -> list[str]:
    """The configured answer model first, then the other selectable ones, each once."""
    return list(dict.fromkeys([settings.answer_model, *ANSWER_MODELS]))


def answer_models_with_fallback(settings: Settings, selected: str) -> list[str]:
    """The selected answer model, then the fallback; if the selected model is the fallback, the default instead."""
    backup = settings.answer_fallback_model if selected != settings.answer_fallback_model else settings.answer_model
    return list(dict.fromkeys([selected, backup]))


@lru_cache
def get_settings() -> Settings:
    return Settings()


def settings_or_exit() -> Settings:
    """For the command-line steps: a one-line hint instead of a pydantic traceback when .env is missing."""
    try:
        return get_settings()
    except ValidationError:
        raise SystemExit(
            "OPENROUTER_API_KEY is missing or empty. Copy .env.example to .env and set your OpenRouter key."
        ) from None
